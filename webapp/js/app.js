/* ================= App bootstrap ================= */
const App = {
  user: null,
  config: null,

  async init() {
    try {
      this.config = await API.config();
      this.user = await API.me();
    } catch (err) {
      document.getElementById('loader').innerHTML =
        `<div style="text-align:center;padding:20px">
           <div style="font-size:44px">🔒</div>
           <p style="color:#fca5a5">${esc(err.message || 'Ошибка авторизации')}</p>
           <p class="muted">Открой казино через кнопку в боте</p>
         </div>`;
      return;
    }

    this.applyConfig();
    this.renderUser();
    document.getElementById('loader').classList.add('hidden');

    // The subscription gate: the player has to be in the channel and the chat.
    let subscribed = true;
    try {
      const sub = await API.subscription();
      subscribed = !!(sub && sub.subscribed);
      if (!subscribed) {
        SubGate.show(this.config.channel_url, this.config.chat_url);
      }
    } catch (err) {
      // If the check itself fails, let the player in — better that than a
      // locked-out casino.
      subscribed = true;
    }

    if (subscribed) {
      document.getElementById('app').classList.remove('hidden');
      this.bindUI();

      await Promise.all([
        Cases.load(),
        Games.load(),
        Profile.load(),
        Deposit.load(),
      ]);
    }

    if (this.user.is_admin) {
      document.querySelectorAll('.admin-tab').forEach(el => el.classList.remove('hidden'));
      Admin.load();
    }

    if (tg) {
      tg.setHeaderColor('#050810');
      tg.setBackgroundColor('#050810');
      tg.enableClosingConfirmation();
    }
  },

  applyConfig() {
    if (!this.config) return;
    const multi = document.getElementById('multiLink');
    if (multi) multi.href = this.config.multi_link_url
      || this.config.channel_url
      || '#';
    const chat = document.getElementById('chatLink');
    if (chat) chat.href = this.config.chat_url
      || this.config.multi_link_url
      || '#';
  },

  renderUser() {
    const u = this.user;
    document.getElementById('balance').textContent = fmt(u.balance);
    document.getElementById('userTag').textContent =
      u.username ? '@' + u.username : (u.first_name || 'Игрок');
  },

  updateBalance(b) {
    if (typeof b !== 'number') return;
    this.user.balance = b;
    document.getElementById('balance').textContent = fmt(b);
  },

  async loadMe() {
    try {
      this.user = await API.me();
      this.renderUser();
    } catch (e) { /* keep the old balance */ }
  },

  bindUI() {
    // tabs (top + bottom nav share the same data-tab attribute)
    document.querySelectorAll('[data-tab]').forEach(tab => {
      tab.onclick = () => {
        document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
        document.querySelectorAll('.nav-btn').forEach(t => t.classList.remove('active'));
        document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));

        const name = tab.dataset.tab;
        document.getElementById('tab-' + name).classList.add('active');
        document.querySelectorAll(`[data-tab="${name}"]`).forEach(t => t.classList.add('active'));

        if (name === 'profile') Profile.load();
        if (name === 'deposit') Deposit.load();
        if (name === 'admin') Admin.load();
      };
    });

    document.getElementById('modalOpenBtn').onclick = () => Cases.openSelected();
    document.getElementById('winClose').onclick = () => closeModal('winOverlay');

    document.getElementById('invBtn').onclick = () => {
      openModal('invModal');
      Profile.loadInventory();
    };

    document.getElementById('promoBtn').onclick = () => Profile.redeemPromo();
    document.getElementById('promoCode').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') Profile.redeemPromo();
    });

    document.getElementById('copyRef').onclick = () => {
      const link = document.getElementById('refLink').dataset.link;
      if (!link) return;
      const done = () => toast('Ссылка скопирована', 'ok');
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(link).then(done).catch(() => fallbackCopy(link, done));
      } else {
        fallbackCopy(link, done);
      }
    };

    // admin
    document.getElementById('adminSearchBtn').onclick = () => Admin.search();
    document.getElementById('adminSearch').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') Admin.search();
    });
    document.getElementById('adminAddCase').onclick = () => Admin.editCase(null);
    document.getElementById('adminAddDrop').onclick = () => Admin.editDrop(null);
    document.getElementById('promoAdminCreate').onclick = () => Admin.createPromo();
    document.getElementById('editSaveBtn').onclick = () => {
      if (Admin.editing && Admin.editing.type === 'drop') Admin.saveDrop();
      else Admin.saveCase();
    };

    // deposit
    document.getElementById('depSubmit').onclick = () => Deposit.submit();

    // haptics
    if (tg) {
      document.addEventListener('click', () => {
        try { tg.HapticFeedback.selectionChanged(); } catch (e) {}
      }, { passive: true });
    }
  },
};

function fallbackCopy(text, done) {
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.style.position = 'fixed';
  ta.style.opacity = '0';
  document.body.appendChild(ta);
  ta.select();
  try { document.execCommand('copy'); done(); } catch (e) { toast('Не удалось скопировать', 'error'); }
  document.body.removeChild(ta);
}

document.addEventListener('DOMContentLoaded', () => App.init());
