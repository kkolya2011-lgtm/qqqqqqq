// Checks the music player and the crane's hidden prizes.
//
// Run: node tests/music_crane_check.js [base-url]
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const BASE = process.argv[2] || 'http://127.0.0.1:8080';
const WEBAPP = path.join(__dirname, '..', 'webapp');
const PAGE = path.join(WEBAPP, '_mc_check.html');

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
      `${BASE}/webapp/_mc_check.html`,
    ],
    { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 32 * 1024 * 1024 },
  );

  console.log(`--- ${name} ---`);
  checks(out);
}

// 1) the music player
dump(
  'music player',
  `setTimeout(function(){
     var bar = document.getElementById('musicBar');
     var pick = document.getElementById('musicPick');
     document.title = 'MUSIC=' + (bar && !bar.classList.contains('hidden'))
       + '|TRACKS=' + (pick ? pick.options.length : 0)
       + '|ON=' + (document.getElementById('musicToggle')
           ? document.getElementById('musicToggle').textContent : '?');
   }, 3000);`,
  (out) => {
    const m = out.match(/MUSIC=([^|]*)\|TRACKS=(\d+)\|ON=(.)/);
    if (!m) { problems.push('the music player did not report its state'); return; }
    console.log(`  visible=${m[1]} tracks=${m[2]} button=${m[3]}`);
    if (m[1] !== 'true') problems.push('the music bar is hidden');
    if (Number(m[2]) < 5) problems.push('the playlist has fewer than 5 tracks');
    if (!out.includes('music-power')) problems.push('the on/off button is missing');
    if (!out.includes('music-next') && !out.includes('musicNext')) {
      problems.push('the next-track button is missing');
    }
  },
);

// 2) the crane prizes stay hidden behind question marks
dump(
  'crane prizes',
  `setTimeout(function(){
     document.querySelector('[data-tab="games"]').click();
     document.querySelector('.game-card[data-game="crane"]').click();
   }, 1800);
   setTimeout(function(){
     var qs = document.querySelectorAll('.crane-q').length;
     var imgs = document.querySelectorAll('.crane-prizes img').length;
     document.title = 'QS=' + qs + '|IMGS=' + imgs;
   }, 3200);`,
  (out) => {
    const m = out.match(/QS=(\d+)\|IMGS=(\d+)/);
    if (!m) { problems.push('the crane did not report its prizes'); return; }
    console.log(`  question marks=${m[1]} pictures=${m[2]}`);
    if (Number(m[1]) < 5) problems.push('the crane has fewer than 5 question marks');
    if (Number(m[2]) !== 0) problems.push('the crane still shows prize pictures');
  },
);

// 3) the two promo links
dump(
  'promo links',
  `setTimeout(function(){
     document.title = 'LINKS='
       + (document.getElementById('multiLink') ? 'multi' : '-')
       + ',' + (document.getElementById('chatLink') ? 'chat' : '-');
   }, 2500);`,
  (out) => {
    const m = out.match(/LINKS=([\w,-]+)/);
    if (!m) { problems.push('the promo links did not render'); return; }
    console.log(`  links=${m[1]}`);
    if (!m[1].includes('multi')) problems.push('the multi link is missing');
    if (!m[1].includes('chat')) problems.push('the chat link is missing');
  },
);

fs.unlinkSync(PAGE);

if (problems.length) {
  console.log('\nPROBLEMS FOUND:');
  problems.forEach((p) => console.log('  - ' + p));
  process.exit(1);
}
console.log('\nOK');
