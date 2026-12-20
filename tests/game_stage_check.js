// Verifies every game stage renders on a deployed server.
// Writes a driver page into webapp/ (served by the app itself) and loads it
// over HTTP, so relative asset paths resolve the same way as in production.
//
// Run: node tests/game_stage_check.js [base-url]
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const BASE = process.argv[2] || 'http://127.0.0.1:8080';
const WEBAPP = path.join(__dirname, '..', 'webapp');
const PAGE = path.join(WEBAPP, '_stage_check.html');

const GAMES = [
  ['shells', 'shellsStage'],
  ['crane', 'craneStage'],
  ['roulette', 'rouletteWheel'],
  ['rocket', 'rocketMult'],
  ['mines', 'minesGrid'],
  ['upgrader', 'upTarget'],
  ['plinko', 'plinkoBoard'],
  ['darts', 'dartsBoard'],
  ['wheel', 'wheelSvg'],
  ['rps', 'rpsChoices'],
];

const results = {};
let failed = 0;

for (const [game, marker] of GAMES) {
  const script =
    `<script>setTimeout(function(){` +
    `document.querySelector('[data-tab="games"]').click();` +
    `document.querySelector('.game-card[data-game="${game}"]').click();` +
    `},1800)</script>`;

  // The preview page already loads the real app scripts; append the driver.
  let html = fs.readFileSync(path.join(WEBAPP, 'preview.html'), 'utf8');
  html = html.replace('</body>', script + '</body>');
  fs.writeFileSync(PAGE, html, 'utf8');

  // Serve the driver page from the same origin as the app so assets resolve.
  const out = execFileSync(EDGE, [
    '--headless=new', '--disable-gpu', '--no-sandbox',
    '--virtual-time-budget=10000', '--dump-dom', `${BASE}/webapp/_stage_check.html`,
  ], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 32 * 1024 * 1024 });

  const rendered = out.includes(marker);
  const cleared = !out.includes('stage-empty');
  results[game] = { rendered, cleared };
  if (!rendered || !cleared) failed++;
  console.log(`${game.padEnd(9)} rendered=${rendered}  stage_cleared=${cleared}`);
}

fs.unlinkSync(PAGE);
console.log('\n' + (failed === 0 ? 'ALL GAME STAGES OK' : `${failed} STAGE(S) FAILED`));
process.exit(failed === 0 ? 0 : 1);
