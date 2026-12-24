// middleware/from_openapi.py in JavaScript, for the page: a first contract
// from an API's own description. tests/test_page.py compares the two.
const Draft = (() => {
  const isObject = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
  const resolve = (doc, node) => {
    for (let i = 0; i < 20 && isObject(node) && '$ref' in node; i++) {
      let at = doc;
      for (const part of decodeURIComponent(node.$ref).replace(/^[#/]+/, '').split('/')) {
        const key = part.replace(/~1/g, '/').replace(/~0/g, '~');
        if (at === null || typeof at !== 'object' || !Object.hasOwn(at, key)) return {};
        at = at[key];
      }
      node = at;
    }
    return isObject(node) ? node : {};
  };
  const fields = (doc, given, depth = 0) => {
    const schema = resolve(doc, given), out = new Map();
    if (depth > 12) return out;
    for (const part of [...(schema.allOf || []), ...(schema.anyOf || []), ...(schema.oneOf || [])])
      for (const [name, value] of fields(doc, part, depth + 1)) out.set(name, value);
    for (const [name, rule] of Object.entries(schema.properties || {}))
      out.set(name, [resolve(doc, rule), (schema.required || []).includes(name)]);
    return out;
  };
  const body = (doc, operation) => {
    const given = (operation.parameters || []).map((p) => resolve(doc, p)).find((p) => p.in === 'body');
    if (given) return given.schema;
    const content = resolve(doc, operation.requestBody || {}).content || {};
    return (Object.entries(content).find(([kind]) => kind.includes('json')) || [0, {}])[1].schema;
  };
  const rule = (schema) => {
    const values = (schema.enum || ('const' in schema ? [schema.const] : [])).filter((v) => v !== null);
    if (values.length && values.every((v) => typeof v === 'string' || typeof v === 'boolean')) return [{ choice: [...new Set(values)] }];
    if (schema.type === 'boolean') return [{ choice: [true, false] }];
    if (schema.type === 'integer') return 'minimum' in schema && 'maximum' in schema
      ? [{ int: [schema.minimum, schema.maximum] }] : [null, 'a number without lowest and highest value'];
    return [null, schema.type === 'string' ? 'free text' : `${Array.isArray(schema.type) ? 'a mix of types' : schema.type || 'a mix of types'} is not supported`];
  };
  const takesJson = (doc, operation) => {
    const { content } = resolve(doc, operation.requestBody || {});
    return !(operation.parameters || []).some((p) => p.in === 'formData')
      && (!content || Object.keys(content).some((kind) => kind.includes('json')));
  };
  // Every write operation that takes JSON, with 1 for each part of the path to fill in.
  const routes = (doc) => Object.entries(isObject(doc) && isObject(doc.paths) ? doc.paths : {}).flatMap(([path, item]) =>
    ['post', 'put', 'patch'].filter((m) => isObject(item) && item[m] && takesJson(doc, item[m]))
      .map((m) => ({ name: `${m.toUpperCase()} ${path.replace(/\{[^/]*?\}/g, '1')}`, operation: item[m] })));
  // { config, leftOut: [[field, required, why]] }. The limit is for the caller to set.
  const draft = (doc, route, requests) => {
    const json = {}, leftOut = [];
    for (const [name, [schema, required]] of fields(doc, body(doc, route.operation))) {
      const [found, why] = rule(schema);
      if (found) json[name] = found; else leftOut.push([name, required, why]);
    }
    return { leftOut, config: { max_bytes_out: 1e9, routes: { [route.name]: { max_requests: requests, ...(Object.keys(json).length ? { json } : {}) } } } };
  };
  return { routes, draft };
})();
if (typeof module !== 'undefined') module.exports = Draft;
