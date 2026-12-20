// Collects the browser console errors while the web app runs.
//
// Chromium writes the console to stderr when --enable-logging is on, so the
// page is driven through every game and the log is scanned for errors.
//
// Run: node tests/console_check.js [base-url]
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const BASE = process.argv[2] || 'http://127.0.0.1:8080';
const WEBAPP = path.join(__dirname, '..', 'webapp');
const PAGE = path.join(WEBAPP, '_console_check.html');

const GAMES = ['shells', 'crane', 'roulette', 'rocket', 'mines', 'upgrader',
  'plinko', 'darts', 'wheel', 'rps'];

const script = `<script>
const games = ${JSON.stringify(GAMES)};
let i = 0;
function nextGame() {
  if (i >= games.length) return;
  const id = games[i++];
  document.querySelector('[data-tab="games"]').click();
  const card = document.querySelector('.game-card[data-game="' + id + '"]');
  if (card) card.click();
  setTimeout(nextGame, 700);
}
setTimeout(nextGame, 1500);
</script>`;

let html = fs.readFileSync(path.join(WEBAPP, 'preview.html'), 'utf8');
html = html.replace('</body>', script + '</body>');
fs.writeFileSync(PAGE, html, 'utf8');

let stderr = '';
try {
  execFileSync(
    EDGE,
    [
      '--headless=new', '--disable-gpu', '--no-sandbox',
      '--enable-logging=stderr', '--v=0',
      '--virtual-time-budget=16000', '--dump-dom',
      `${BASE}/webapp/_console_check.html`,
    ],
    { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 32 * 1024 * 1024 },
  );
} catch (e) {
  stderr = String(e.stderr || '');
}
fs.unlinkSync(PAGE);

// Only real page errors matter, not Chromium's own noise.
const noise = [
  'GPU', 'gpu', 'Voice', 'voice', 'dbus', 'Fontconfig', 'bluetooth',
  'DEPRECATED', 'registration response', 'crashpad', 'Vulkan', 'vulkan',
  'Unable to move the mouse', 'Failed to connect', 'network_service',
];
const lines = stderr.split('\n');
const errors = lines.filter((l) => {
  const t = l.trim();
  if (!t) return false;
  if (noise.some((n) => t.includes(n))) return false;
  return /ERROR|Uncaught|TypeError|ReferenceError|SyntaxError|is not a function|is not defined|CONSOLE/i.test(t);
});

console.log('console lines scanned:', lines.length);
if (errors.length) {
  console.log('\nERRORS FOUND:');
  [...new Set(errors)].slice(0, 25).forEach((e) => console.log('  ' + e.trim().slice(0, 220)));
  process.exit(1);
}
console.log('\nNO CONSOLE ERRORS');
