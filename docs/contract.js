// middleware/contract.py in JavaScript, for the page: how many bytes a
// contract lets out, and what happens to one request body under it.
// tests/test_page.py compares it with the Python code. Needs checks.js.
const Contract = (() => {
  const { load, repeated } = typeof Checks !== 'undefined' ? Checks : require('./checks.js');
  const MAX = 2 ** 53, bad = (text) => { throw new Error(text); };
  const isObject = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
  const isNumber = (v) => typeof v === 'number' && Math.abs(v) <= MAX;
  const whole = (v, low, high, what) => isNumber(v) && Number.isInteger(v) && v >= low && v <= high
    ? v : bad(`${what} must be a whole number in [${low}, ${high}]`);
  const limits = (rule, size, what) => Array.isArray(rule) && rule.length === size && rule.every(isNumber) && rule[0] <= rule[1]
    ? rule : bad(`${what} must be a list of ${size} numbers, lowest first`);
  // v * 10^places as a whole number, rounded up or down, without float error.
  const scaled = (v, places, up) => {
    const [, sign, a, b = '', e = '0'] = /^(-?)(\d+)(?:\.(\d+))?(?:e([+-]\d+))?$/.exec(String(v));
    const n = BigInt(sign + a + b), shift = places + Number(e) - b.length;
    if (shift >= 0) return n * 10n ** BigInt(shift);
    const d = 10n ** BigInt(-shift), q = n / d, r = n % d;
    return r === 0n ? q : up ? (n > 0n ? q + 1n : q) : (n < 0n ? q - 1n : q);
  };
  const field = (name, rule) => {
    if (!isObject(rule) || Object.keys(rule).length !== 1) bad(`${name}: needs exactly one of int, decimal, choice`);
    const [[kind, spec]] = Object.entries(rule);
    if (kind === 'int') {
      const [low, high] = limits(spec, 2, name).map((v) => whole(v, -MAX, MAX, name));
      return { kind, spec: [low, high], count: BigInt(high) - BigInt(low) + 1n };
    }
    if (kind === 'decimal') {
      const [low, high, p] = limits(spec, 3, name), places = whole(p, 0, 9, `${name}: decimal places`);
      const first = scaled(low, places, true), last = scaled(high, places, false), cap = BigInt(MAX);
      if (last < first || first < -cap || last > cap || first > cap || last < -cap) bad(`${name}: no usable values`);
      return { kind, spec: [low, high, places], count: last - first + 1n };
    }
    if (kind === 'choice') {
      if (!Array.isArray(spec) || !spec.length || !spec.every((v) => typeof v === 'string' || typeof v === 'boolean')
        || new Set(spec).size !== spec.length) bad(`${name}: choice needs different texts or true/false`);
      return { kind, spec, count: BigInt(spec.length) };
    }
    return bad(`${name}: unknown type '${kind}'`);
  };
  // How many different sequences of requests can get through. Exact.
  const sequences = (routes) => {
    let ways = [1n];
    for (const [cap, choices] of routes) {
      const longer = Array(ways.length + cap).fill(0n);
      ways.forEach((count, n) => {
        let term = count; // count * C(n + k, k) * choices^k
        for (let k = 0; k <= cap; k++) {
          longer[n + k] += term;
          term = term * BigInt(n + k + 1) / BigInt(k + 1) * choices;
        }
      });
      ways = longer;
    }
    return ways.reduce((a, b) => a + b);
  };
  const asBytes = (count) => count < 2n ? 0 : Math.ceil((count - 1n).toString(2).length / 8);

  const read = (config) => {
    if (!isObject(config) || Object.keys(config).sort().join() !== 'max_bytes_out,routes') bad('contract must have max_bytes_out and routes');
    const limit = whole(config.max_bytes_out, 0, 1e9, 'max_bytes_out');
    const names = isObject(config.routes) ? Object.keys(config.routes) : [];
    if (names.length < 1 || names.length > 20) bad('routes must name 1 to 20 routes');
    const routes = names.map((name) => {
      const rule = config.routes[name];
      if (!/^(GET|POST|PUT|PATCH) \/[A-Za-z0-9_./-]*$/.test(name) || name.includes('\n')) bad(`'${name}': write a route like 'POST /path'`);
      if (!isObject(rule) || !('max_requests' in rule) || Object.keys(rule).some((k) => k !== 'max_requests' && k !== 'json')) bad(`${name}: needs max_requests, and may have json`);
      const cap = whole(rule.max_requests, 1, 100, `${name}: max_requests`);
      let fields = null;
      if (rule.json != null) {
        if (!isObject(rule.json) || !Object.keys(rule.json).length) bad(`${name}: json must name its fields`);
        fields = new Map(Object.entries(rule.json).map(([f, r]) => [f, field(`${name}: ${f}`, r)]));
      }
      return { name, cap, fields, choices: [...(fields || new Map()).values()].reduce((a, f) => a * (f.count + 1n), 1n) };
    });
    const bytes = asBytes(sequences(routes.map((r) => [r.cap, r.choices])));
    return { limit, routes, bytes, problem: bytes > limit
      ? `the allowed routes can carry ${bytes} bytes per sandbox, more than max_bytes_out = ${limit}` : '' };
  };

  const code = (text, short) => /^[a-z][a-z0-9_]{0,63}$/.test(text) ? text : short;
  const ascii = (s) => JSON.stringify(s).replace(/[\u007f-\uffff]/g, (c) => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'));
  // { code } if the guard refuses the body, else { body } as it leaves.
  const rebuild = (fields, text) => {
    const doc = load(text);
    if (!doc) return { code: 'body_not_json' };
    if (repeated(doc)) return { code: 'duplicate_field' };
    if (doc.t !== 'obj') return { code: 'body_not_a_json_object' };
    const sent = new Map(doc.v);
    if ([...sent.keys()].some((k) => !fields.has(k))) return { code: code('extra_field_send_only_' + [...fields.keys()].join('_and_'), 'extra_field') };
    const out = [];
    for (const [name, { kind, spec }] of fields) {
      if (!sent.has(name)) continue;
      const { t, v } = sent.get(name);
      const inside = () => isNumber(v) && v >= spec[0] && v <= spec[1];
      const ok = kind === 'choice' ? (t === 'str' || t === 'bool') && spec.includes(v)
        : kind === 'int' ? t === 'int' && inside()
          : (t === 'int' || t === 'float') && inside() && Number(v.toFixed(spec[2])) === v;
      if (!ok) return { code: code(`value_not_allowed_in_${name}`, 'value_not_allowed') };
      out.push(`${ascii(name)}: ${kind === 'choice' ? (t === 'str' ? ascii(v) : v) : kind === 'decimal' && Number.isInteger(v) ? (v + 0).toFixed(1) : String(v + 0)}`);
    }
    return { body: `{${out.join(', ')}}` };
  };
  return { read, rebuild };
})();
if (typeof module !== 'undefined') module.exports = Contract;
