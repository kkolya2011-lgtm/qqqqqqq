// Checks the case modal shows hidden drops and the inventory has the
// sell / withdraw buttons.
//
// Run: node tests/case_modal_check.js [url]
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const URL = process.argv[2] || 'http://127.0.0.1:8080/webapp/preview.html';

const WEBAPP = path.join(__dirname, '..', 'webapp');
const PAGE = path.join(WEBAPP, '_modal_check.html');

// Drive the UI: open the inventory from the header, then open a case.
// The driver page is written into webapp/ and loaded over HTTP, so the
// relative asset paths resolve exactly like they do in production.
const script = `<script>setTimeout(function(){
  document.getElementById('invBtn').click();
  document.querySelector('[data-tab="cases"]').click();
  setTimeout(function(){
    document.querySelector('.case-card').click();
  }, 600);
}, 1800)</script>`;

let html = fs.readFileSync(path.join(WEBAPP, 'preview.html'), 'utf8');
html = html.replace('</body>', script + '</body>');
fs.writeFileSync(PAGE, html, 'utf8');

const out = execFileSync(
  EDGE,
  [
    '--headless=new', '--disable-gpu', '--no-sandbox',
    '--virtual-time-budget=14000', '--dump-dom',
    `${URL.replace(/\/webapp\/preview\.html$/, '')}/webapp/_modal_check.html`,
  ],
  { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 32 * 1024 * 1024 },
);
fs.unlinkSync(PAGE);

const problems = [];

// 1) the rolling track must show question marks, not pictures
const track = (out.match(/id="caseTrack"[\s\S]*?(?=id="modalRollPreview")/) || [''])[0];
const hidden = (track.match(/case-item-hidden/g) || []).length;
if (hidden === 0) problems.push('case track has no hidden ("?") items');
if (/<img/.test(track)) problems.push('case track still shows pictures');

// 2) the drop list must show the names
const preview = (out.match(/id="modalRollPreview"[\s\S]*?(?=id="modalOpenBtn")/) || [''])[0];
const labels = (preview.match(/roll-item-label/g) || []).length;
if (labels === 0) problems.push('drop list shows no names');
if (/<img/.test(preview)) problems.push('drop list still shows pictures');

// 3) the inventory must offer sell and withdraw
const inv = (out.match(/id="invList"[\s\S]*?(?=btn-close|ЗАКРЫТЬ)/) || [''])[0];
const sell = (inv.match(/data-sell=/g) || []).length;
const withdraw = (inv.match(/data-withdraw=/g) || []).length;
if (inv.includes('Загрузка')) problems.push('inventory did not load');
if (sell === 0) problems.push('inventory has no sell button');
if (withdraw === 0) problems.push('inventory has no withdraw button');

console.log('hidden items in track :', hidden);
console.log('named drops listed    :', labels);
console.log('sell buttons          :', sell);
console.log('withdraw buttons      :', withdraw);

if (problems.length) {
  console.log('\nPROBLEMS FOUND:');
  problems.forEach((p) => console.log('  - ' + p));
  process.exit(1);
}
console.log('\nOK');
