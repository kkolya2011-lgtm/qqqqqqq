// Checks the minimal channel/chat link.
//
// The old design had two big banner cards; now there is a single slim link
// that points at the multi link.  The href is filled in from /api/config,
// so the check waits for it.
//
// Run: node tests/promo_link_check.js [url]
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const URL = process.argv[2] || 'http://127.0.0.1:8080/webapp/preview.html';
const WEBAPP = path.join(__dirname, '..', 'webapp');
const PAGE = path.join(WEBAPP, '_promo_check.html');

// The page writes the link into the title so the DOM dump can read it.
const script = `<script>
setTimeout(function(){
  var a = document.getElementById('multiLink');
  document.title = 'HREF=' + (a ? a.getAttribute('href') : 'none');
}, 2500);
</script>`;

let html = fs.readFileSync(path.join(WEBAPP, 'preview.html'), 'utf8');
html = html.replace('</body>', script + '</body>');
fs.writeFileSync(PAGE, html, 'utf8');

const out = execFileSync(
  EDGE,
  [
    '--headless=new', '--disable-gpu', '--no-sandbox',
    '--virtual-time-budget=14000', '--dump-dom',
    URL.replace(/\/webapp\/preview\.html$/, '') + '/webapp/_promo_check.html',
  ],
  { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 32 * 1024 * 1024 },
);
fs.unlinkSync(PAGE);

const problems = [];

// 1) the single minimal link must be there
if (!out.includes('id="multiLink"')) problems.push('the multi link is missing');

// 2) the old banners must be gone
if (out.includes('id="channelBanner"')) problems.push('the old channel banner is still there');
if (out.includes('id="chatBanner"')) problems.push('the old chat banner is still there');
if (out.includes('Наш канал')) problems.push('the old "Наш канал" card is still there');
if (out.includes('Наш чат')) problems.push('the old "Наш чат" card is still there');
if (out.includes('promo-banners')) problems.push('the old banner grid is still there');

// 3) the href must have been filled in from the config
const m = out.match(/HREF=([^"<]*)/);
const href = m ? m[1].trim() : '';
if (!href || href === 'none') problems.push('the multi link has no href');
else if (href === '#') problems.push('the multi link href is still the placeholder');
else console.log('multi link href:', href);

// 4) it must be a slim element, not a big card
if (!out.includes('promo-link-text')) problems.push('the minimal link markup is missing');

if (problems.length) {
  console.log('\nPROBLEMS FOUND:');
  problems.forEach((p) => console.log('  - ' + p));
  process.exit(1);
}
console.log('\nOK — one minimal link');
