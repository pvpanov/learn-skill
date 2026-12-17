// Unit test of leadPlan in submit-to-tutor.js: node test_lead.js <path to submit-to-tutor.js>
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const a = src.indexOf('  function leadEnd(line) {');
const b = src.indexOf('  function fillText(parent, text, lead) {');
if (a < 0 || b < 0) { console.log('FAIL: functions not found'); process.exit(1); }
const leadPlan = new Function(src.slice(a, b) + '\nreturn leadPlan;')();
const lead = (t) => { const p = leadPlan(t), ls = t.split(/\r?\n/); return Object.keys(p).map((k) => ls[k].slice(0, p[k])).join(' | '); };
const cases = [
  ['Right. The gate keeps the state because u is near 1. More detail follows here.', 'Right. The gate keeps the state because u is near 1.'],
  ['Right.\n\nThe keep fraction is $0.9$ per step, so 40 steps leave 1.5%. Then more.', 'Right. | The keep fraction is $0.9$ per step, so 40 steps leave 1.5%.'],
  ['**Right.** The gate keeps the state. More.', ''],
  ['Partial: you named the gate, e.g. the forget gate, but not its input. The input matters.', 'Partial: you named the gate, e.g. the forget gate, but not its input.'],
  ['The value is 0.94 here, not 0.9. Check the row.', 'The value is 0.94 here, not 0.9.'],
  ['With $h_t = u\\,h_{t-1}. x$ odd maths the bound holds. Next.', 'With $h_t = u\\,h_{t-1}. x$ odd maths the bound holds.'],
  ['One sentence only, nothing after it.', ''],
  ['Right.', ''],
  ['Wrong.\n**The state is not reset.** It decays.', 'Wrong.'],
  ['No end mark on this first line\nSecond line here.', 'No end mark on this first line'],
  ['Is the bound tight? It is, for the constant gate. Otherwise not.', 'Is the bound tight?'],
];
let ok = true;
for (const [t, want] of cases) {
  const got = lead(t);
  if (got !== want) { ok = false; console.log('FAIL', JSON.stringify(t), '->', JSON.stringify(got), 'want', JSON.stringify(want)); }
}
console.log(ok ? 'lead ok (' + cases.length + ' cases)' : 'lead FAILED');
process.exit(ok ? 0 : 1);
