// Renders the shells game and the rocket flight and reports what the DOM
// actually contains.
//
// Run: node tests/game_art_check.js [base-url]
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const BASE = process.argv[2] || 'http://127.0.0.1:8080';
const WEBAPP = path.join(__dirname, '..', 'webapp');
const PAGE = path.join(WEBAPP, '_art_check.html');

const problems = [];

// --- the shells game -------------------------------------------------
{
  const script =
    `<script>setTimeout(function(){` +
    `document.querySelector('[data-tab="games"]').click();` +
    `document.querySelector('.game-card[data-game="shells"]').click();` +
    `},1800)</script>`;

  let html = fs.readFileSync(path.join(WEBAPP, 'preview.html'), 'utf8');
  html = html.replace('</body>', script + '</body>');
  fs.writeFileSync(PAGE, html, 'utf8');

  const out = execFileSync(
    EDGE,
    [
      '--headless=new', '--disable-gpu', '--no-sandbox',
      '--virtual-time-budget=12000', '--dump-dom',
      `${BASE}/webapp/_art_check.html`,
    ],
    { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 32 * 1024 * 1024 },
  );

  const glasses = (out.match(/shell-\d\.png/g) || []);
  const unique = [...new Set(glasses)];
  console.log('glasses in the DOM :', unique.join(', ') || 'none');
  if (unique.length < 3) problems.push('the three glasses are not all on the page');
  if (out.includes('🥛')) problems.push('the emoji glass is still there');
}

// --- the rocket flight ------------------------------------------------
{
  const script =
    `<script>setTimeout(function(){` +
    `document.querySelector('[data-tab="games"]').click();` +
    `document.querySelector('.game-card[data-game="rocket"]').click();` +
    `},1800)</script>`;

  let html = fs.readFileSync(path.join(WEBAPP, 'preview.html'), 'utf8');
  html = html.replace('</body>', script + '</body>');
  fs.writeFileSync(PAGE, html, 'utf8');

  const out = execFileSync(
    EDGE,
    [
      '--headless=new', '--disable-gpu', '--no-sandbox',
      '--virtual-time-budget=12000', '--dump-dom',
      `${BASE}/webapp/_art_check.html`,
    ],
    { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 32 * 1024 * 1024 },
  );

  const hasPath = out.includes('rocket-path');
  console.log('diagonal path shown :', hasPath);
  if (!hasPath) problems.push('the diagonal flight path is missing');

  // the ship must start in the bottom-left corner
  const ship = (out.match(/class="rocket-ship"[^>]*style="([^"]*)"/) || ['', ''])[1];
  console.log('ship start style   :', ship || 'inline');
  if (ship && !/left:\s*8%/.test(ship)) {
    problems.push('the ship does not start in the corner: ' + ship);
  }
}

fs.unlinkSync(PAGE);

if (problems.length) {
  console.log('\nPROBLEMS FOUND:');
  problems.forEach((p) => console.log('  - ' + p));
  process.exit(1);
}
console.log('\nOK');
