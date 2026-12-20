// Inspects the rendered DOM so the selectors used by the other checks can
// be verified.
//
// Run: node tests/dom_inspect.js [url]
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

const tabs = [...out.matchAll(/data-tab="([a-z]+)"/g)].map((m) => m[1]);
console.log('tab buttons:', [...new Set(tabs)].join(', '));

console.log('case-card class present:', out.includes('class="case-card"'));
const first = out.match(/class="case-card"[\s\S]{0,320}/);
console.log('first case-card:', first ? first[0].replace(/\s+/g, ' ').slice(0, 280) : 'none');

console.log('invList present:', out.includes('id="invList"'));
console.log('caseTrack present:', out.includes('id="caseTrack"'));
console.log('modalRollPreview present:', out.includes('id="modalRollPreview"'));

const invBlock = (out.match(/id="invList"[\s\S]{0,600}/) || [''])[0];
console.log('invList block:', invBlock.replace(/\s+/g, ' ').slice(0, 400));
