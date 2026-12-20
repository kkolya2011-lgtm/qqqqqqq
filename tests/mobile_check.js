// Checks the web app on a phone-sized viewport.
//
// The game stage has to fit into a narrow screen without overflowing, and
// the new games must still render.
//
// Run: node tests/mobile_check.js [base-url]
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const BASE = process.argv[2] || 'http://127.0.0.1:8080';
const WEBAPP = path.join(__dirname, '..', 'webapp');
const PAGE = path.join(WEBAPP, '_mobile_check.html');

// A phone-sized viewport: 390x844 (iPhone 14).
const script = `<script>
setTimeout(function(){
  document.querySelector('[data-tab="games"]').click();
  document.querySelector('.game-card[data-game="rocket"]').click();
}, 1500);
</script>`;

let html = fs.readFileSync(path.join(WEBAPP, 'preview.html'), 'utf8');
html = html.replace('</body>', script + '</body>');
fs.writeFileSync(PAGE, html, 'utf8');

const out = execFileSync(
  EDGE,
  [
    '--headless=new', '--disable-gpu', '--no-sandbox',
    '--window-size=390,844',
    '--virtual-time-budget=12000', '--dump-dom',
    `${BASE}/webapp/_mobile_check.html`,
  ],
  { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 32 * 1024 * 1024 },
);
fs.unlinkSync(PAGE);

const problems = [];

// 1) the rocket must be there
if (!out.includes('rocket-svg')) problems.push('rocket did not render');
if (!out.includes('rocket-star')) problems.push('the star field is missing');

// 2) nothing may stick out of the viewport: look for a fixed pixel width
//    that is wider than the screen.
const wide = out.match(/(?:width|min-width):\s*(\d{3,4})px/g) || [];
const offenders = wide
  .map((s) => parseInt(s.match(/(\d{3,4})/)[1], 10))
  .filter((w) => w > 400);
if (offenders.length) {
  problems.push(`elements wider than the phone screen: ${[...new Set(offenders)].join(', ')}`);
}

// 3) the tab bar must still be there
if (!out.includes('data-tab="deposit"')) problems.push('the tab bar is missing');

console.log('rocket rendered :', out.includes('rocket-svg'));
console.log('stars          :', (out.match(/rocket-star/g) || []).length);
console.log('wide elements  :', [...new Set(offenders)].join(', ') || 'none');

if (problems.length) {
  console.log('\nPROBLEMS FOUND:');
  problems.forEach((p) => console.log('  - ' + p));
  process.exit(1);
}
console.log('\nMOBILE LAYOUT OK');
