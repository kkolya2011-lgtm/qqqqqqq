/* ================= API client ================= */
const tg = window.Telegram && window.Telegram.WebApp ? window.Telegram.WebApp : null;

if (tg) {
  tg.ready();
  tg.expand();
  tg.enableClosingConfirmation();
}

const API = {
  async request(path, options = {}) {
    const initData = tg ? tg.initData : '';
    const opts = {
      method: options.method || 'GET',
      headers: {
        'Content-Type': 'application/json',
        'X-Init-Data': initData || '',
      },
    };
    if (options.body) opts.body = JSON.stringify(options.body);

    const res = await fetch(path, opts);
    let data = null;
    try { data = await res.json(); } catch (e) { data = null; }

    if (!res.ok) {
      const msg = (data && data.detail) ? data.detail : `Ошибка ${res.status}`;
      const err = new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
      err.status = res.status;
      throw err;
    }
    return data;
  },

  config()         { return this.request('/api/config'); },
  me()             { return this.request('/api/me'); },
  subscription()   { return this.request('/api/subscription'); },
  cases()          { return this.request('/api/cases'); },
  openCase(slug)   { return this.request('/api/cases/open', { method: 'POST', body: { slug } }); },
  history()        { return this.request('/api/history'); },
  referral()       { return this.request('/api/referral'); },
  bindReferral(c)  { return this.request('/api/referral', { method: 'POST', body: { code: c } }); },
  promo(c)         { return this.request('/api/promo', { method: 'POST', body: { code: c } }); },
  inventory()      { return this.request('/api/inventory'); },
  sellInventoryItem(id) { return this.request(`/api/inventory/${id}/sell`, { method: 'POST' }); },
  withdrawInventoryItem(id) { return this.request(`/api/inventory/${id}/withdraw`, { method: 'POST' }); },
  games()          { return this.request('/api/games'); },
  startGame(g, b)  { return this.request('/api/games/start', { method: 'POST', body: { game: g, ...b } }); },
  action(g, a, b)  { return this.request('/api/games/action', { method: 'POST', body: { game: g, action: a, ...b } }); },

  adminDashboard()      { return this.request('/api/admin/dashboard'); },
  adminSearchUsers(q)   { return this.request(`/api/admin/users?q=${encodeURIComponent(q)}`); },
  adminUser(id)         { return this.request(`/api/admin/users/${id}`); },
  adminBalance(id, amt, note) {
    return this.request(`/api/admin/users/${id}/balance`, { method: 'POST', body: { amount: amt, note: note || 'admin' } });
  },
  adminBan(id, banned, reason) {
    return this.request(`/api/admin/users/${id}/ban`, { method: 'POST', body: { banned, reason } });
  },
  adminCases()    { return this.request('/api/admin/cases'); },
  adminSaveCase(c) { return this.request('/api/admin/cases', { method: 'POST', body: c }); },
  adminDrops()    { return this.request('/api/admin/drops'); },
  adminSaveDrop(d) { return this.request('/api/admin/drops', { method: 'POST', body: d }); },
  adminDeleteDrop(id) { return this.request(`/api/admin/drops/${id}`, { method: 'DELETE' }); },
  adminSettings() { return this.request('/api/admin/settings'); },
  adminSetSetting(k, v) { return this.request('/api/admin/settings', { method: 'POST', body: { key: k, value: String(v) } }); },
  adminDeposits()    { return this.request('/api/admin/deposits'); },
  adminApproveDeposit(id) { return this.request(`/api/admin/deposits/${id}/approve`, { method: 'POST', body: { note: 'confirmed' } }); },
  adminRejectDeposit(id)  { return this.request(`/api/admin/deposits/${id}/reject`, { method: 'POST', body: { note: 'rejected' } }); },
  adminPromos()      { return this.request('/api/admin/promos'); },
  adminCreatePromo(p) { return this.request('/api/admin/promos', { method: 'POST', body: p }); },
  adminBroadcasts()  { return this.request('/api/admin/broadcasts'); },
  adminSendBroadcast(text) {
    return this.request('/api/admin/broadcasts', { method: 'POST', body: { text } });
  },
  adminTogglePromo(id) { return this.request(`/api/admin/promos/${id}/toggle`, { method: 'POST' }); },

  depositMethods()   { return this.request('/api/deposits/methods'); },
  createDeposit(m, a) { return this.request('/api/deposits/create', { method: 'POST', body: { method: m, amount: a } }); },
  depositInvoice(id)  { return this.request(`/api/deposits/${id}/invoice`, { method: 'POST' }); },
  verifyDeposit(id)   { return this.request(`/api/deposits/${id}/verify`, { method: 'POST' }); },
  myDeposits()       { return this.request('/api/deposits'); },
  qrUrl(payload)     { return `/api/deposits/qr?payload=${encodeURIComponent(payload)}`; },
};

/* ================= UI helpers ================= */
function toast(message, type = '') {
  const el = document.getElementById('toast');
  el.textContent = message;
  el.className = `toast show ${type}`;
  clearTimeout(el._timer);
  el._timer = setTimeout(() => { el.className = 'toast'; }, 2600);
}

function fmt(n) {
  const v = Number(n || 0);
  // TON amounts: keep up to 4 decimals, drop trailing zeros
  const s = v.toFixed(4).replace(/\.?0+$/, '');
  return Number(s).toLocaleString('ru-RU', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 4,
  });
}

function fmtTime(iso) {
  if (!iso) return '';
  const d = new Date(iso.endsWith('Z') ? iso : iso + 'Z');
  return d.toLocaleString('ru-RU', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
}

function fmtDuration(sec) {
  sec = Math.max(0, Math.floor(sec));
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = sec % 60;
  if (h > 0) return `${h}ч ${m}м`;
  if (m > 0) return `${m}м ${s}с`;
  return `${s}с`;
}

function openModal(id) { document.getElementById(id).classList.add('open'); }
function closeModal(id) { document.getElementById(id).classList.remove('open'); }

/** Render an image URL or an emoji fallback. */
function art(item, fallback = '🎁') {
  if (item && item.image) {
    return `<img src="${esc(item.image)}" alt="${esc(item.name || '')}" loading="lazy">`;
  }
  return esc(fallback);
}

function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, (m) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[m]));
}

document.addEventListener('click', (e) => {
  const closeBtn = e.target.closest('[data-close]');
  if (closeBtn) closeModal(closeBtn.dataset.close);
  if (e.target.classList.contains('modal')) e.target.classList.remove('open');
});
