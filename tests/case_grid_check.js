// Dumps the rendered case grid so the layout can be verified from the DOM.
// Run: node tests/case_grid_check.js [url]
const { execFileSync } = require('child_process');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const URL = process.argv[2] || 'http://127.0.0.1:8080/webapp/preview.html';

const out = execFileSync(
  EDGE,
  [
    '--headless=new', '--disable-gpu', '--no-sandbox',
    '--virtual-time-budget=12000', '--dump-dom', URL,
  ],
  { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 32 * 1024 * 1024 },
);

const start = out.indexOf('id="casesGrid"');
const end = out.indexOf('id="gamesGrid"');
const grid = start >= 0 ? out.slice(start, end > start ? end : start + 20000) : '';

const cards = grid.match(/class="case-card"/g) || [];
const descs = grid.match(/class="case-desc"/g) || [];
const priceLines = [...grid.matchAll(/class="case-price-line[^"]*">([^<]*)</g)].map((m) => m[1].trim());
const covers = [...grid.matchAll(/<img[^>]+src="([^"]+)"/g)].map((m) => m[1]);
const descTexts = [...grid.matchAll(/class="case-desc">([^<]*)</g)].map((m) => m[1].trim());

console.log('case cards      :', cards.length);
console.log('descriptions    :', descs.length);
console.log('cover images    :', covers.length);
console.log('');
console.log('--- price lines ---');
priceLines.forEach((p) => console.log('  ' + p));
console.log('');
console.log('--- descriptions ---');
descTexts.forEach((d) => console.log('  ' + d.slice(0, 70)));
console.log('');
console.log('--- covers ---');
covers.forEach((c) => console.log('  ' + c));

const broken = covers.filter((c) => !c.startsWith('/webapp/img/'));
if (broken.length) {
  console.log('\nNON-LOCAL IMAGE REFS: ' + broken.join(', '));
  process.exit(1);
}
if (cards.length !== 7) {
  console.log('\nEXPECTED 7 CASES, GOT ' + cards.length);
  process.exit(1);
}
console.log('\nOK');
