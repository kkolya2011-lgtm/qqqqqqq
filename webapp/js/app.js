/* ================= App bootstrap ================= */
const App = {
  user: null,

  async init() {
    try {
      this.user = await API.me();
    } catch (err) {
      document.getElementById('loader').innerHTML =
        `<div style="text-align:center;padding:20px">
           <div style="font-size:44px">🔒</div>
           <p style="color:#ff8f98">${esc(err.message || 'Ошибка авторизации')}</p>
           <p class="muted">Открой казино через кнопку в боте</p>
         </div>`;
      return;
    }

    this.renderUser();
    document.getElementById('loader').classList.add('hidden');
    document.getElementById('app').classList.remove('hidden');

    this.bindUI();

    await Promise.all([
      Cases.load(),
      Games.load(),
      History.load(),
    ]);

    if (this.user.is_admin) {
      document.querySelector('.admin-tab').classList.remove('hidden');
      Admin.load();
    }

    if (tg) {
      tg.setHeaderColor('#0b0b11');
      tg.setBackgroundColor('#0b0b11');
      tg.enableClosingConfirmation();
    }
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

  bindUI() {
    // tabs
    document.querySelectorAll('.tab').forEach(tab => {
      tab.onclick = () => {
        document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
        document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
        tab.classList.add('active');
        document.getElementById('tab-' + tab.dataset.tab).classList.add('active');

        if (tab.dataset.tab === 'history') History.load();
        if (tab.dataset.tab === 'admin') Admin.load();
      };
    });

    // case modal
    document.getElementById('modalOpenBtn').onclick = () => Cases.openSelected();

    // win overlay
    document.getElementById('winClose').onclick = () => closeModal('winOverlay');

    // admin
    document.getElementById('adminSearchBtn').onclick = () => Admin.search();
    document.getElementById('adminSearch').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') Admin.search();
    });
    document.getElementById('adminAddCase').onclick = () => Admin.editCase(null);
    document.getElementById('adminAddDrop').onclick = () => Admin.editDrop(null);
    document.getElementById('editSaveBtn').onclick = () => {
      if (Admin.editing && Admin.editing.type === 'drop') Admin.saveDrop();
      else Admin.saveCase();
    };

    // haptics
    if (tg) {
      document.addEventListener('click', () => {
        try { tg.HapticFeedback.selectionChanged(); } catch (e) {}
      }, { passive: true });
    }
  },
};

document.addEventListener('DOMContentLoaded', () => App.init());
