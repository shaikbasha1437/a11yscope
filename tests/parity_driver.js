// Runs the browser demo engine (docs/*.js) under Node and prints results as JSON
// (used by tests/test_demo.py to check the browser demo against the Python package).
const fs = require('fs');
const path = require('path');
const A = require(path.join(__dirname, '..', 'docs', 'a11yscope.js'));

const job = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = { version: A.VERSION, cases: [] };
for (const c of job.cases) {
  try {
    const file = A.checkSource(c.text, c.path, c.disabled === undefined ? null : c.disabled);
    const result = A.buildResult([file], c.failOn || 'error');
    const reports = {};
    for (const f of ['text', 'json', 'markdown', 'sarif', 'html']) reports[f] = A.render(result, f);
    out.cases.push({ file, result, reports });
  } catch (e) {
    out.cases.push({ error: 'UNEXPECTED ' + (e.stack || e) });
  }
}
process.stdout.write(JSON.stringify(out));
