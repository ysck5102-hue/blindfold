#!/usr/bin/env python3
"""A first contract from an API's own description (OpenAPI 3 or Swagger 2).

    python3 middleware/from_openapi.py api.json "POST /visits" > contract.json

Keeps the fields whose values the description limits: a list of allowed
texts, true or false, and whole numbers with a lowest and highest value.
Leaves out everything else and says so, first of all free text. A required
field that it has to leave out is marked: give it a `choice` list or an `int`
range yourself, or do not allow the route. The limit in the result is what
the contract can carry; lower it if that is more than you want.

    python3 middleware/from_openapi.py api.json --count

counts the write operations that take free text. JSON only, standard
library only.
"""
import argparse
import json
import re
import sys
from urllib.parse import unquote

import contract

WRITES = "post", "put", "patch"
# Fields people write in. Fixed before we counted anything.
NOTES = re.compile(r"(^|_)(note|notes|comment|comments|description|details"
                   r"|message|text|body|reason|remarks?|summary|title"
                   r"|subject|content|instructions?|memo|metadata)$")


def resolve(doc, node):
    """Follows $ref within the document."""
    for _ in range(20):
        if not (isinstance(node, dict) and "$ref" in node):
            break
        ref, node = node["$ref"], doc
        for part in unquote(ref).lstrip("#/").split("/"):
            part = part.replace("~1", "/").replace("~0", "~")
            try:
                node = node[int(part) if isinstance(node, list) else part]
            except (KeyError, IndexError, ValueError, TypeError):
                return {}  # the description points at nothing
    return node if isinstance(node, dict) else {}


def fields(doc, schema):
    """{name: (schema, required)} of an object, allOf/anyOf/oneOf merged."""
    schema, out = resolve(doc, schema), {}
    for part in (*schema.get("allOf", ()), *schema.get("anyOf", ()),
                 *schema.get("oneOf", ())):
        out.update(fields(doc, part))
    for name, rule in schema.get("properties", {}).items():
        out[name] = resolve(doc, rule), name in schema.get("required", ())
    return out


def body(doc, operation):
    """The schema of the request body, or None."""
    for param in operation.get("parameters", ()):
        param = resolve(doc, param)
        if param.get("in") == "body":
            return param.get("schema")
    form = {p["name"]: p for p in (resolve(doc, p) for p in
                                   operation.get("parameters", ()))
            if p.get("in") == "formData"}
    if form:
        return {"properties": form,
                "required": [n for n, p in form.items() if p.get("required")]}
    content = resolve(doc, operation.get("requestBody", {})).get("content", {})
    for kind, value in content.items():
        if "json" in kind or "form" in kind:
            return value.get("schema")
    return None


def free_text(doc, schema, path="", seen=()):
    """Paths of the text fields the description does not limit: a string
    without allowed values, pattern or format. Looks into objects and lists."""
    schema = resolve(doc, schema)
    if id(schema) in seen or len(seen) > 12:
        return
    seen = *seen, id(schema)
    kinds = schema.get("type", ())
    kinds = [kinds] if isinstance(kinds, str) else kinds
    if "string" in kinds and not {"enum", "const", "pattern",
                                  "format"} & set(schema):
        yield path
    for part in (*schema.get("allOf", ()), *schema.get("anyOf", ()),
                 *schema.get("oneOf", ())):
        yield from free_text(doc, part, path, seen)
    for name, rule in schema.get("properties", {}).items():
        yield from free_text(doc, rule, f"{path}.{name}".lstrip("."), seen)
    if "items" in schema:
        yield from free_text(doc, schema["items"], path + "[]", seen)


def count(doc):
    """Write operations, those with a body, those with any free text in it,
    and those where a field of that kind is meant for people's words."""
    total = with_body = text = notes = 0
    for item in doc["paths"].values():
        for method in WRITES:
            if method in item:
                total += 1
                schema = body(doc, item[method])
                if schema is None:
                    continue
                with_body += 1
                found = set(free_text(doc, schema))
                text += bool(found)
                notes += any(NOTES.search(re.sub(
                    r"(?<=[a-z])(?=[A-Z])", "_", p.replace("[]", "").split(
                        ".")[-1]).lower()) for p in found)
    return {"writes": total, "with_body": with_body, "free_text": text,
            "notes": notes}


def rule_for(schema):
    """The contract's rule for a field, or why there is none."""
    values = schema.get("enum", [schema["const"]] if "const" in schema else ())
    if values and all(isinstance(v, (str, bool)) for v in values):
        return {"choice": list(dict.fromkeys(values))}, ""
    if schema.get("type") == "boolean":
        return {"choice": [True, False]}, ""
    if schema.get("type") == "integer":
        if {"minimum", "maximum"} <= set(schema):
            return {"int": [schema["minimum"], schema["maximum"]]}, ""
        return None, "a number without lowest and highest value"
    if schema.get("type") == "string":
        return None, "free text"
    return None, f"{schema.get('type', 'an unknown type')} is not supported"


def draft(doc, routes, requests):
    """(contract, [(route, field, required, why it was left out)])"""
    config, left_out = {"max_bytes_out": 0, "routes": {}}, []
    for route in routes:
        method, path = route.split(" ", 1)
        try:
            operation = doc["paths"][path][method.lower()]
        except KeyError:
            raise SystemExit(f"{route}: not in this description") from None
        rules = {}
        for name, (schema, required) in fields(
                doc, body(doc, operation) or {}).items():
            rule, why = rule_for(schema)
            if rule:
                rules[name] = rule
            else:
                left_out.append((route, name, required, why))
        config["routes"][route] = {"max_requests": requests,
                                   **({"json": rules} if rules else {})}
    config["max_bytes_out"] = contract.Contract(
        {**config, "max_bytes_out": 10**9}).budget
    return config, left_out


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("api", help="OpenAPI or Swagger file, JSON")
    parser.add_argument("routes", nargs="*", help='such as "POST /visits"')
    parser.add_argument("--requests", type=int, default=4,
                        help="most requests per route and sandbox")
    parser.add_argument("--count", action="store_true")
    args = parser.parse_args()
    with open(args.api, encoding="utf-8") as f:
        doc = json.load(f)
    if args.count:
        print(json.dumps(count(doc)))
        return
    config, left_out = draft(doc, args.routes, args.requests)
    print(json.dumps(config, indent=2))
    for route, name, required, why in left_out:
        print(f"left out: {route} {name}: {why}"
              + (" (REQUIRED by the API)" if required else ""),
              file=sys.stderr)
    print(f"at most {config['max_bytes_out']} bytes per sandbox",
          file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except contract.Bad as problem:
        raise SystemExit(f"ERROR: {problem}")
