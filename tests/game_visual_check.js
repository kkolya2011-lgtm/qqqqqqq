// Checks that the new game visuals are really in the DOM.
//
// Run: node tests/game_visual_check.js [base-url]
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const BASE = process.argv[2] || 'http://127.0.0.1:8080';
const WEBAPP = path.join(__dirname, '..', 'webapp');
const PAGE = path.join(WEBAPP, '_visual_check.html');

// game id -> markers that must appear in the rendered stage
const CHECKS = {
  rocket: [
    'rocket-sky',        // the star field
    'rocket-star',       // individual stars
    'rocket-svg',        // the ship as SVG
    'rocket-flame',      // the exhaust flame
    'rocket-meter',      // the multiplier bar
    'rocket-tick',       // the multiplier ticks
    'rocket-path',       // the diagonal flight path
  ],
  shells: [
    'shell-0.png',       // the glass artwork
    'shell-2.png',
  ],
  plinko: [
    'plinko-peg',        // the nails
    'plinko-ball',       // the ball
    'plinko-slot',       // the slots
  ],
  darts: [
    'darts-svg',         // the board
    'darts-dart',        // the dart
  ],
  wheel: [
    'wheel-svg',         // the wheel
    'wheel-pointer',     // the pointer
  ],
  rps: [
    'rps-arena',
    'rps-choice',
  ],
};

const problems = [];

for (const [game, markers] of Object.entries(CHECKS)) {
  const script =
    `<script>setTimeout(function(){` +
    `document.querySelector('[data-tab="games"]').click();` +
    `document.querySelector('.game-card[data-game="${game}"]').click();` +
    `},1800)</script>`;

  let html = fs.readFileSync(path.join(WEBAPP, 'preview.html'), 'utf8');
  html = html.replace('</body>', script + '</body>');
  fs.writeFileSync(PAGE, html, 'utf8');

  const out = execFileSync(
    EDGE,
    [
      '--headless=new', '--disable-gpu', '--no-sandbox',
      '--virtual-time-budget=10000', '--dump-dom',
      `${BASE}/webapp/_visual_check.html`,
    ],
    { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 32 * 1024 * 1024 },
  );

  const missing = markers.filter((m) => !out.includes(m));
  if (missing.length) problems.push(`${game}: missing ${missing.join(', ')}`);
  console.log(`${game.padEnd(8)} markers ok=${missing.length === 0}` +
    (missing.length ? `  missing: ${missing.join(', ')}` : ''));
}

fs.unlinkSync(PAGE);

if (problems.length) {
  console.log('\nPROBLEMS FOUND:');
  problems.forEach((p) => console.log('  - ' + p));
  process.exit(1);
}
console.log('\nALL GAME VISUALS OK');
