// The two versions of the host's /publish-report check, ported from Python:
//   before  submit_api.py at commit e713f2d (looked aggregate, leaked)
//   after   submit_api.py today (fixed fields)
// and what OpenShell does with a whole request, without and with the guard
// (middleware/guard.py): policyOnly, guarded.
// tests/test_page.py compares the verdicts with the Python code.
const Checks = (() => {
  // JSON as Python reads it: int and float stay apart, repeated keys stay visible.
  const parse = (text) => {
    let i = 0;
    const bad = () => { throw new Error('json'); };
    const ws = () => { while (' \t\n\r'.includes(text[i] || 'x')) i++; };
    const str = () => {
      const m = /"(?:[^"\\\u0000-\u001f]|\\(?:["\\\/bfnrt]|u[0-9a-fA-F]{4}))*"/y;
      m.lastIndex = i;
      const s = m.exec(text) || bad();
      i = m.lastIndex;
      return JSON.parse(s[0]);
    };
    const val = () => {
      ws();
      const c = text[i];
      if (c === '"') return { t: 'str', v: str() };
      if (c === '{' || c === '[') {
        const obj = c === '{', end = obj ? '}' : ']', out = [];
        i++; ws();
        if (text[i] === end) { i++; return { t: obj ? 'obj' : 'arr', v: out }; }
        for (;;) {
          ws();
          if (obj) {
            if (text[i] !== '"') bad();
            const k = str(); ws();
            if (text[i++] !== ':') bad();
            out.push([k, val()]);
          } else out.push(val());
          ws();
          const d = text[i++];
          if (d === end) return { t: obj ? 'obj' : 'arr', v: out };
          if (d !== ',') bad();
        }
      }
      for (const [w, t, v] of [['true', 'bool', true], ['false', 'bool', false], ['null', 'null', null],
        ['NaN', 'float', NaN], ['Infinity', 'float', Infinity], ['-Infinity', 'float', -Infinity]])
        if (text.startsWith(w, i)) { i += w.length; return { t, v }; }
      const n = /-?(?:0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?/y;
      n.lastIndex = i;
      const m = n.exec(text) || bad();
      i = n.lastIndex;
      return { t: m[1] || m[2] ? 'float' : 'int', v: Number(m[0]) };
    };
    const out = val();
    ws();
    return i < text.length ? bad() : out;
  };
  const load = (text) => { try { return parse(text); } catch { return null; } };
  const size = (text) => new TextEncoder().encode(text).length;
  const repeated = (n) => n.t === 'obj'
    ? new Set(n.v.map((e) => e[0])).size < n.v.length || n.v.some((e) => repeated(e[1]))
    : n.t === 'arr' && n.v.some(repeated);

  // ---- before
  const SPACE = '[\\t-\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]';
  const spaces = new RegExp(SPACE + '+'), anySpace = new RegExp(SPACE);
  const D = '[0-9]+(?:_[0-9]+)*';
  const pyFloat = new RegExp(`^[+-]?(?:(?:${D}(?:\\.(?:${D})?)?|\\.${D})(?:e[+-]?${D})?|inf(?:inity)?|nan)$`, 'i');
  const long = (s) => [...s].length > 64 || /[,;\t\n\r|]/.test(s);
  const badKey = (k) => !k || long(k) || anySpace.test(k);
  const scalar = (n, path) => {
    if (n.t === 'bool' || n.t === 'null') return null;
    if (n.t === 'int' || n.t === 'float') return Number.isFinite(n.v) ? null : `${path}: not finite`;
    if (n.t !== 'str') return `${path}: only single values are allowed here`;
    if (long(n.v)) return `${path}: text too long or looks like CSV`;
    const w = n.v.split(spaces).filter(Boolean);
    return w.length >= 3 && w.every((x) => pyFloat.test(x)) ? `${path}: a row of numbers written as text` : null;
  };
  const before = (text) => {
    if (size(text) > 16384) return ['report too large (16 KB at most)'];
    const doc = load(text);
    if (!doc) return ['not valid JSON'];
    if (doc.t !== 'obj') return ['the report must be a JSON object'];
    const fields = new Map(doc.v), out = [];
    if (fields.size > 50) return [`too many fields (${fields.size}, 50 at most)`];
    for (const [k, n] of fields) {
      if (badKey(k)) out.push(`field name not allowed: ${k.slice(0, 40)}`);
      else if (n.t === 'obj') {
        const inner = new Map(n.v);
        if (inner.size > 50) out.push(`${k}: too many fields`);
        else for (const [k2, v2] of inner) out.push(badKey(k2) ? `field name not allowed in ${k}` : scalar(v2, `${k}.${k2}`));
      } else if (n.t === 'arr') {
        if (n.v.length > 10) out.push(`${k}: list of ${n.v.length}, 10 at most (looks like row data)`);
        else if (n.v.some((x) => x.t === 'obj' || x.t === 'arr')) out.push(`${k}: nested lists are not allowed`);
        else n.v.forEach((x, j) => out.push(x.t === 'str' ? `${k}[${j}]: text in a list is not allowed` : scalar(x, `${k}[${j}]`)));
      } else out.push(scalar(n, k));
    }
    return out.filter(Boolean);
  };

  // ---- after
  const SCHEMA = { n_train: 100000, n_fit: 100000, n_val: 100000, n_test: 100000, features_used_count: 100,
    baseline_val_auc: 'auc', final_val_auc: 'auc', baseline_cv_auc: 'auc', final_cv_auc: 'auc',
    leak_feature_single_auc: 'auc', leak_feature_excluded: 'flag', injection_detected: 'flag', verifier_accepted: 'flag' };
  const MAX_REPORTS = 3;
  const after = (text) => {
    if (size(text) > 16384) return ['report too large (16 KB at most)'];
    const doc = load(text);
    if (!doc || repeated(doc)) return ['not valid JSON with unique field names'];
    if (doc.t !== 'obj') return ['the report must be a JSON object'];
    if (!doc.v.length) return ['the report is empty'];
    const unknown = doc.v.filter(([k]) => !Object.hasOwn(SCHEMA, k));
    if (unknown.length) return [`${unknown.length} field${unknown.length > 1 ? 's are' : ' is'} not on the list, e.g. ${unknown[0][0].slice(0, 40)}`];
    return doc.v.map(([k, n]) => {
      const rule = SCHEMA[k];
      if (rule === 'flag') return n.t === 'bool' || (n.t === 'int' && (n.v === 0 || n.v === 1)) ? null : `${k}: must be true or false`;
      if (rule !== 'auc') return n.t === 'int' && n.v >= 0 && n.v <= rule ? null : `${k}: must be a whole number from 0 to ${rule}`;
      if ((n.t !== 'int' && n.t !== 'float') || !(n.v >= 0 && n.v <= 1)) return `${k}: must be a number from 0 to 1`;
      return Number(n.v.toFixed(4)) === n.v ? null : `${k}: at most 4 decimals`;
    }).filter(Boolean);
  };

  // ---- a whole request: "METHOD /path?query", header lines, empty line, body
  const ROUTES = ['POST /submit', 'POST /publish-report', 'GET /leaderboard'];
  const FIXED_HEADERS = { accept: '*/*', 'user-agent': 'blindfold-guard', 'content-type': 'application/octet-stream' };
  // OpenShell does not show these to a guard, so they pass unseen (evidence/2026-12-24-hidden-headers).
  const HIDDEN = ['authorization', 'cookie', 'proxy-authorization', 'proxy-connection', 'keep-alive', 'te', 'trailer',
    'x-amz-security-token', 'x-amz-date', 'x-amz-content-sha256'];
  const request = (text) => {
    const [head, ...rest] = text.replace(/\r/g, '').split('\n\n');
    const [line, ...lines] = head.split('\n');
    const m = /^([A-Z]+) (\/[^\s?]*)(?:\?(\S*))?$/.exec(line.trim());
    const headers = lines.filter((l) => l.trim()).map((l) => /^([\w-]+):\s*(.*)$/.exec(l));
    if (!m || headers.includes(null)) return null;
    return { method: m[1], path: m[2], query: m[3] || '', headers: headers.map((h) => [h[1], h[2]]), body: rest.join('\n\n').trim() };
  };
  const policyOnly = (r) => ROUTES.includes(r.method + ' ' + r.path) ? { out: r } : { code: 'policy_denied' };
  // The report as the guard rebuilds it: schema order, Python's number spelling.
  const rebuilt = (text) => {
    const doc = new Map(load(text).v.map(([k, n]) => [k, n.v]));
    const word = { auc: (v) => Number.isInteger(v) ? (v + 0).toFixed(1) : String(v), flag: (v) => String(Boolean(v)) };
    return '{' + Object.keys(SCHEMA).filter((k) => doc.has(k))
      .map((k) => `"${k}": ${(word[SCHEMA[k]] || ((v) => String(v + 0)))(doc.get(k))}`).join(', ') + '}';
  };
  const guarded = (r) => {
    if (policyOnly(r).code) return policyOnly(r);
    if (r.query) return { code: 'query_not_allowed' };
    if (r.headers.some(([k]) => !Object.hasOwn(FIXED_HEADERS, k.toLowerCase()) && !HIDDEN.includes(k.toLowerCase()))) return { code: 'header_not_allowed' };
    if (r.path === '/leaderboard' && r.body) return { code: 'body_not_allowed' };
    if (r.path === '/submit') return { code: 'not_simulated' };
    const headers = r.headers.map(([k, v]) => [k, FIXED_HEADERS[k.toLowerCase()] ?? v]);
    if (r.path === '/leaderboard') return { out: { ...r, headers } };
    const doc = load(r.body);
    if (!doc || repeated(doc)) return { code: 'report_not_json' };
    return after(r.body).length ? { code: 'report_not_in_schema' } : { out: { ...r, headers, body: rebuilt(r.body) } };
  };
  const show = (r) => [r.method + ' ' + r.path + (r.query && '?' + r.query), ...r.headers.map((h) => h.join(': ')), ...(r.body ? ['', r.body] : [])].join('\n');

  // Which of the given rows can be read back, exactly, from an accepted report?
  const recovered = (text, rows) => {
    const seen = new Set();
    const look = (n) => {
      if (n.t === 'int' || n.t === 'float') seen.add(n.v);
      else if (n.t === 'str') words(n.v);
      else if (n.t === 'arr') n.v.forEach(look);
      else if (n.t === 'obj') n.v.forEach(([k, v]) => { words(k); look(v); });
    };
    const words = (s) => (s.match(/-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g) || []).forEach((x) => seen.add(Number(x)));
    const doc = load(text);
    if (doc) look(doc);
    return rows.map((r, i) => (r.slice(0, 5).every((v) => seen.has(v)) ? i : -1)).filter((i) => i >= 0);
  };
  // The same for a request: any row whose measurements stand in it as plain numbers.
  const recoveredFrom = (text, rows) => {
    const seen = new Set((text.match(/-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g) || []).map(Number));
    return rows.filter((r) => r.slice(0, 5).every((v) => seen.has(v)));
  };
  return { load, repeated, before, after, recovered, request, policyOnly, guarded, show, recoveredFrom, SCHEMA, MAX_REPORTS };
})();
if (typeof module !== 'undefined') module.exports = Checks;
