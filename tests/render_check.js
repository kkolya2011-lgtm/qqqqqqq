// Headless render check: drives the WebApp in Edge and dumps the DOM.
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const URL = process.argv[2] || 'http://127.0.0.1:8080/webapp/preview.html';
const OUT = process.argv[3] || path.join(process.env.TEMP, 'dom.html');

const dump = execFileSync(EDGE, [
  '--headless=new', '--disable-gpu', '--no-sandbox',
  '--virtual-time-budget=9000', '--dump-dom', URL,
], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 32 * 1024 * 1024 });

fs.writeFileSync(OUT, dump, 'utf8');

const count = (re) => (dump.match(re) || []).length;
const text = (id) => {
  const m = dump.match(new RegExp(`id="${id}"[^>]*>([^<]*)<`));
  return m ? m[1].trim() : null;
};

const report = {
  app_visible: !/id="app" class="app hidden"/.test(dump),
  case_cards: count(/class="case-card"/g),
  game_cards: count(/class="game-card"/g),
  roll_items: count(/class="roll-item"/g),
  stat_cards: count(/class="stat-card"/g),
  user_rows: count(/class="user-row"/g),
  drop_rows: count(/class="drop-row"/g),
  case_rows: count(/class="case-row"/g),
  setting_rows: count(/class="setting-row"/g),
  balance: text('balance'),
  user: text('userTag'),
  free_badge: text('freeCaseBadge'),
  admin_tab_hidden: /class="tab admin-tab hidden"/.test(dump),
};
console.log(JSON.stringify(report, null, 2));
