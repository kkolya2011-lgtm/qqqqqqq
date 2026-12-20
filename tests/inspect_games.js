// Lists the game cards found in the rendered page.
//
// Run: node tests/inspect_games.js [url]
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

const cards = [...out.matchAll(/data-game="([a-z]+)"/g)].map((m) => m[1]);
console.log('game cards:', JSON.stringify(cards));
console.log('game-list present:', out.includes('game-list'));
console.log('gamesGrid present:', out.includes('gamesGrid'));
const m = out.match(/id="gamesGrid"[\s\S]{0,300}/);
console.log('gamesGrid block:', m ? m[0].replace(/\s+/g, ' ').slice(0, 260) : 'none');
