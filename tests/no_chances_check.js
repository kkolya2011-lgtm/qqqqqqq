// Checks that drop chances are not exposed to players.
//
// The chance table stays editable in the admin panel, but the game UI must
// not show percentages.
//
// Run: node tests/no_chances_check.js [url]
const { execFileSync } = require('child_process');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const URL = process.argv[2] || 'http://127.0.0.1:8080/webapp/preview.html';

const out = execFileSync(
  EDGE,
  [
    '--headless=new', '--disable-gpu', '--no-sandbox',
    '--virtual-time-budget=14000', '--dump-dom', URL,
  ],
  { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 32 * 1024 * 1024 },
);

// The case modal is only filled when a case is opened, so look at the
// static markup plus the rendered hint text.
const problems = [];

// 1) the modal hint must not be the old "Шансы: ..." list
const hintEl = (out.match(/id="modalCaseHint"[^>]*>([^<]*)</) || [])[1] || '';
if (hintEl.trim().startsWith('Шансы')) {
  problems.push('modal hint still shows "Шансы:"');
}

// 2) the case cards must not carry a percentage (ignore CSS like width:100%)
const cardBlock = (out.match(/id="casesGrid"[\s\S]*?(?=id="gamesGrid"|id="tab-deposit")/) || [''])[0];
const cardText = cardBlock.replace(/style="[^"]*"/g, '').replace(/class="[^"]*"/g, '');
if (/\d+(\.\d+)?\s*%/.test(cardText)) {
  const m = cardText.match(/.{0,40}\d+(\.\d+)?\s*%.{0,20}/);
  problems.push('case card shows a percentage: ' + (m ? m[0].trim() : ''));
}

// 3) the drop preview tooltip must not contain the chance
if (/title="[^"]*\d+(\.\d+)?\s*%/.test(out)) problems.push('drop tooltip shows a chance');

// 4) the deposit tab must not mention chance either
const depBlock = (out.match(/id="tab-deposit"[\s\S]*?(?=id="tab-profile")/) || [''])[0];
const depText = depBlock.replace(/style="[^"]*"/g, '').replace(/class="[^"]*"/g, '');
if (/\d+(\.\d+)?\s*%/.test(depText)) {
  const m = depText.match(/.{0,40}\d+(\.\d+)?\s*%.{0,20}/);
  problems.push('deposit tab shows a percentage: ' + (m ? m[0].trim() : ''));
}

if (problems.length) {
  console.log('PROBLEMS FOUND:');
  problems.forEach((p) => console.log('  - ' + p));
  process.exit(1);
}
console.log('OK — no drop chances shown to players');
