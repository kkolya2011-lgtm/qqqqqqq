// Checks the deposit tab renders on a deployed server.
// Run: node tests/deposit_tab_check.js [url]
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

const count = (re) => (out.match(re) || []).length;

console.log('deposit tab button :', out.includes('data-tab="deposit"'));
console.log('deposit panel      :', out.includes('id="tab-deposit"'));
console.log('method cards       :', count(/class="dep-method"/g));
console.log('history rows       :', count(/class="history-row"/g));

const titles = [...out.matchAll(/class="dep-method-title">([^<]+)</g)].map((m) => m[1]);
titles.forEach((t) => console.log('   method:', t));

const rates = [...out.matchAll(/class="dep-method-rate">([^<]+)</g)].map((m) => m[1].trim());
rates.forEach((r) => console.log('   rate  :', r));

const ok =
  out.includes('data-tab="deposit"') &&
  count(/class="dep-method"/g) === 3 &&
  !out.includes('Telegram Gram');
console.log('\n' + (ok ? 'OK' : 'UNEXPECTED'));
process.exit(ok ? 0 : 1);
