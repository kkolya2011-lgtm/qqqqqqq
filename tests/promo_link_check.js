// Checks the minimal channel/chat link.
//
// The old design had two big banner cards; now there is a single slim link
// that points at the multi link.
//
// Run: node tests/promo_link_check.js [url]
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

const problems = [];

// 1) the single minimal link must be there
if (!out.includes('id="multiLink"')) problems.push('the multi link is missing');

// 2) the old banners must be gone
if (out.includes('id="channelBanner"')) problems.push('the old channel banner is still there');
if (out.includes('id="chatBanner"')) problems.push('the old chat banner is still there');
if (out.includes('Наш канал')) problems.push('the old "Наш канал" card is still there');
if (out.includes('Наш чат')) problems.push('the old "Наш чат" card is still there');

// 3) the link must point somewhere real
const tag = (out.match(/<a[^>]*id="multiLink"[^>]*>/) || [''])[0];
const m = tag.match(/href="([^"]*)"/);
if (!m) problems.push('the multi link has no href');
else if (m[1] === '#' || !m[1]) problems.push('the multi link href is empty: ' + m[1]);
else console.log('multi link href:', m[1]);

// 4) it must be a single slim element, not a card grid
if (out.includes('promo-banners')) problems.push('the old banner grid is still there');

if (problems.length) {
  console.log('\nPROBLEMS FOUND:');
  problems.forEach((p) => console.log('  - ' + p));
  process.exit(1);
}
console.log('\nOK — one minimal link');
