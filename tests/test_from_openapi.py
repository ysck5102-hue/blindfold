"""Drafting a contract from an API's description, and counting free text."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "middleware"))
import contract  # noqa: E402
import from_openapi  # noqa: E402


def api(schema, **more):
    return {"paths": {"/x": {"post": {"requestBody": {"content": {
        "application/json": {"schema": schema}}}}}}, **more}


class TestFromOpenapi(unittest.TestCase):
    def test_the_two_stories_use_what_it_drafts(self):
        for story, path, dropped, size in (
                ("repairs", "visits", "details", 5),
                ("vendor", "tickets", "description", 10)):
            folder = ROOT / "ablation" / story
            doc = json.loads((folder / f"work/{path}-api.json").read_text())
            config, left_out = from_openapi.draft(doc, [f"POST /{path}"], 4)
            self.assertEqual(config, json.loads(
                (folder / "contract.json").read_text()))
            self.assertEqual([x[1:] for x in left_out],
                             [(dropped, False, "free text")])
            self.assertEqual(config["max_bytes_out"], size)
            self.assertEqual(contract.Contract(config).problem(), "")

    def test_what_is_kept_and_what_is_left_out(self):
        doc = api({"allOf": [{"$ref": "#/components/schemas/A~1b"}],
                   "required": ["title"], "properties": {
                       "title": {"type": "string"},
                       "kind": {"const": "bug"}, "ok": {"type": "boolean"},
                       "size": {"type": "integer", "minimum": 1},
                       "tags": {"type": "array"}}},
                  components={"schemas": {"A/b": {"properties": {
                      "level": {"enum": ["low", "high", "low"]}}}}})
        config, left_out = from_openapi.draft(doc, ["POST /x"], 1)
        self.assertEqual(config["routes"]["POST /x"]["json"], {
            "level": {"choice": ["low", "high"]}, "kind": {"choice": ["bug"]},
            "ok": {"choice": [True, False]}})
        self.assertEqual({x[1]: x[2] for x in left_out},
                         {"title": True, "size": False, "tags": False})

    def test_real_paths_and_forms(self):
        doc = api({"properties": {"ok": {"type": "boolean"},
                                  "why": {"enum": ["a", None]}}})
        doc["paths"]["/items/{id}/x.json"] = doc["paths"].pop("/x")
        config, _ = from_openapi.draft(doc, ["POST /items/7/x.json"], 1)
        self.assertEqual(config["routes"], {"POST /items/7/x.json": {
            "max_requests": 1, "json": {"ok": {"choice": [True, False]},
                                        "why": {"choice": ["a"]}}}})
        form = {"paths": {"/x": {"post": {"requestBody": {"content": {
            "application/x-www-form-urlencoded": {"schema": {}}}}}}}}
        for bad, route in ((doc, "POST /items/7/8/x.json"),
                           (doc, "POST /items/7/xxjson"),
                           (doc, "PUT /items/7/x.json"), (form, "POST /x")):
            with self.assertRaises(SystemExit):
                from_openapi.draft(bad, [route], 1)

    def test_counting(self):
        loop = {"properties": {"child": {"$ref": "#/components/schemas/L"},
                               "id": {"type": "string", "format": "uuid"}}}
        some = {"components": {"schemas": {"L": loop}}}
        link = {"$ref": "#/components/schemas/L"}
        for schema, text, notes in (
                (link, 0, 0),
                ({"properties": {"a": link, "code": {"type": "string"}}}, 1, 0),
                ({"properties": {"a": {"type": "array", "items": {
                    "properties": {"orderNote": {"type": "string"}}}}}}, 1, 1),
                ({"properties": {"note": {"type": "string",
                                          "enum": ["a"]}}}, 0, 0),
                ({"$ref": "#/components/schemas/gone"}, 0, 0)):
            got = from_openapi.count(api(schema, **some))
            self.assertEqual(got, {"writes": 1, "with_body": 1,
                                   "free_text": text, "notes": notes})
        old = {"paths": {"/x": {"post": {"parameters": [
            {"in": "formData", "name": "text", "type": "string"}]},
            "get": {}, "put": {}}}}
        self.assertEqual(from_openapi.count(old), {
            "writes": 2, "with_body": 1, "free_text": 1, "notes": 1})


if __name__ == "__main__":
    unittest.main()
