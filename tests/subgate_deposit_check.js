// Checks the subscription gate and the smallest top-ups.
//
// Run: node tests/subgate_deposit_check.js [base-url]
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const BASE = process.argv[2] || 'http://127.0.0.1:8080';
const WEBAPP = path.join(__dirname, '..', 'webapp');
const PAGE = path.join(WEBAPP, '_sd_check.html');

const problems = [];

function dump(name, script, checks) {
  let html = fs.readFileSync(path.join(WEBAPP, 'preview.html'), 'utf8');
  html = html.replace('</body>', `<script>${script}</script></body>`);
  fs.writeFileSync(PAGE, html, 'utf8');

  const out = execFileSync(
    EDGE,
    [
      '--headless=new', '--disable-gpu', '--no-sandbox',
      '--virtual-time-budget=13000', '--dump-dom',
      `${BASE}/webapp/_sd_check.html`,
    ],
    { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 32 * 1024 * 1024 },
  );

  console.log(`--- ${name} ---`);
  checks(out);
}

// 1) the subscription gate is on the page and wired up
dump(
  'subscription gate',
  `setTimeout(function(){
     var b = document.getElementById('sub-block');
     var btn = document.getElementById('subCheck');
     document.title = 'GATE=' + (b ? 'yes' : 'no')
       + '|BTN=' + (btn ? btn.textContent.trim() : 'no')
       + '|BOUND=' + (btn && btn.onclick ? 'yes' : 'no');
   }, 2500);`,
  (out) => {
    const m = out.match(/GATE=(\w*)\|BTN=([^|]*)\|BOUND=(\w*)/);
    if (!m) { problems.push('the subscription gate did not report its state'); return; }
    console.log(`  gate=${m[1]} button="${m[2]}" handler=${m[3]}`);
    if (m[1] !== 'yes') problems.push('the subscription gate is missing');
    if (!m[2].includes('ПОДПИСАЛСЯ')) problems.push('the subscribe button has no text');
    if (m[3] !== 'yes') problems.push('the subscribe button has no click handler');
  },
);

// 2) the button must work on the very first click
dump(
  'first click works',
  `setTimeout(function(){
     var btn = document.getElementById('subCheck');
     var before = btn.className;
     btn.click();
     setTimeout(function(){
       document.title = 'AFTER=' + btn.textContent.trim()
         + '|LOADING=' + (btn.className.indexOf('loading') >= 0 ? 'yes' : 'no')
         + '|BEFORE=' + before;
     }, 2500);
   }, 2200);`,
  (out) => {
    const m = out.match(/AFTER=([^|]*)\|LOADING=(\w*)\|BEFORE=([^"]*)/);
    if (!m) { problems.push('the first click did nothing'); return; }
    console.log(`  after click: "${m[1]}" loading=${m[2]} before="${m[3]}"`);
    // The button must have been released again, otherwise the second click
    // would do nothing.
    if (m[2] === 'yes') problems.push('the button stayed locked after the click');
    if (!m[1].includes('ПОДПИСАЛСЯ')) {
      problems.push('the button text was not restored: ' + m[1]);
    }
  },
);

// 3) the deposit methods show the minimum in their own currency
dump(
  'deposit minimums',
  `setTimeout(function(){
     document.querySelector('[data-tab="deposit"]').click();
   }, 1500);
   setTimeout(function(){
     var mins = [...document.querySelectorAll('.dep-method-min')].map(function(e){
       return e.textContent.trim();
     });
     document.title = 'MINS=' + mins.join('|');
   }, 3200);`,
  (out) => {
    const m = out.match(/MINS=([^"<]*)/);
    if (!m) { problems.push('the deposit minimums did not render'); return; }
    console.log(`  ${m[1]}`);
    if (!m[1].includes('50 ₽')) problems.push('the 50 roubles minimum is missing');
    if (!m[1].includes('50 ⭐')) problems.push('the 50 stars minimum is missing');
    // The amount is formatted for Russian, so it is "0,5 TON".
    if (!/0[,.]5 TON/.test(m[1])) problems.push('the 0.5 TON minimum is missing');
  },
);

fs.unlinkSync(PAGE);

if (problems.length) {
  console.log('\nPROBLEMS FOUND:');
  problems.forEach((p) => console.log('  - ' + p));
  process.exit(1);
}
console.log('\nOK');
