/* ================= Cases module ================= */
const Cases = {
  data: [],
  selected: null,

  async load() {
    const res = await API.cases();
    this.data = res.cases || [];
    this.renderFreeBadge(res.free_case);
    this.render();
  },

  renderFreeBadge(free) {
    const badge = document.getElementById('freeCaseBadge');
    if (!free) return;
    if (free.available) {
      badge.textContent = '🎁 Бесплатный кейс доступен!';
      badge.className = 'badge';
    } else {
      badge.textContent = `⏳ Кейс через ${fmtDuration(free.seconds_left)}`;
      badge.className = 'badge cooling';
    }
  },

  render() {
    const grid = document.getElementById('casesGrid');
    grid.innerHTML = '';
    for (const c of this.data) {
      const el = document.createElement('div');
      el.className = 'case-card';
      el.innerHTML = `
        ${c.is_free ? '<span class="tag-free">FREE</span>' : ''}
        <span class="case-emoji">${c.emoji || '🎁'}</span>
        <div class="case-name">${esc(c.name)}</div>
        <div class="case-price ${c.is_free ? 'free' : ''}">
          ${c.is_free ? 'БЕСПЛАТНО' : fmt(c.price) + ' TON'}
        </div>
      `;
      el.onclick = () => this.open(c);
      grid.appendChild(el);
    }
  },

  open(c) {
    this.selected = c;
    document.getElementById('modalCaseName').textContent = `${c.emoji} ${c.name}`;
    document.getElementById('modalCaseDesc').textContent = c.description || '';

    const preview = document.getElementById('modalRollPreview');
    preview.innerHTML = '';
    for (const item of c.items) {
      const d = document.createElement('div');
      d.className = 'roll-item';
      d.textContent = item.emoji || '🎁';
      d.title = `${item.name} — ${item.chance}% · ${fmt(item.value)} TON`;
      preview.appendChild(d);
    }
    if (!c.items.length) {
      preview.innerHTML = '<div class="muted">Призы настраиваются в админке</div>';
    }

    const btn = document.getElementById('modalOpenBtn');
    btn.textContent = c.is_free ? 'Открыть бесплатно' : `Открыть за ${fmt(c.price)} TON`;
    btn.dataset.slug = c.slug;

    document.getElementById('modalCaseHint').textContent =
      'Шансы предметов: ' + (c.items || []).map(i => `${i.chance}%`).join(' · ');

    openModal('caseModal');
  },

  async openSelected() {
    const btn = document.getElementById('modalOpenBtn');
    const slug = btn.dataset.slug;
    const c = this.data.find(x => x.slug === slug);
    if (!c) return;

    btn.disabled = true;
    const originalText = btn.textContent;
    btn.textContent = 'Открываем…';

    // roll animation
    const preview = document.getElementById('modalRollPreview');
    const items = [...preview.querySelectorAll('.roll-item')];
    items.forEach(i => i.classList.add('rolling'));
    await new Promise(r => setTimeout(r, 1100));

    try {
      const res = await API.openCase(slug);
      items.forEach(i => i.classList.remove('rolling'));
      closeModal('caseModal');
      App.updateBalance(res.balance);

      const p = res.prize;
      const rare = p.value >= 1000;
      Win.show(p.emoji, p.name, p.value, rare);

      if (tg) tg.HapticFeedback.notificationOccurred('success');
      await this.load();
      await History.load();
    } catch (err) {
      items.forEach(i => i.classList.remove('rolling'));
      btn.disabled = false;
      btn.textContent = originalText;
      toast(err.message || 'Ошибка', 'error');
      if (tg) tg.HapticFeedback.notificationOccurred('error');
    }
  },
};

function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, (m) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[m]));
}

/* ================= Win overlay ================= */
const Win = {
  show(emoji, title, value, rare) {
    document.getElementById('winEmoji').textContent = emoji || '🎉';
    document.getElementById('winTitle').textContent = title || 'Поздравляем!';
    const v = document.getElementById('winValue');
    v.textContent = (value >= 0 ? '+' : '') + fmt(value) + ' TON';
    v.className = 'win-value' + (value < 0 ? ' loss' : '');
    openModal('winOverlay');
    if (tg && rare) tg.HapticFeedback.impactOccurred('heavy');
  },
};

/* ================= History ================= */
const History = {
  async load() {
    const list = document.getElementById('historyList');
    try {
      const res = await API.history();
      const items = res.items || [];
      if (!items.length) {
        list.innerHTML = '<div class="muted" style="text-align:center;padding:30px">Пока пусто. Открой кейс! 🎁</div>';
        return;
      }
      list.innerHTML = items.map(it => `
        <div class="history-item">
          <div class="history-left">
            <span class="history-emoji">🎁</span>
            <div>
              <div class="history-name">${esc(it.prize_name)}</div>
              <div class="history-date">${fmtTime(it.created_at)} · цена ${fmt(it.price_paid)} TON</div>
            </div>
          </div>
          <div class="history-value ${it.prize_value > 0 ? '' : 'zero'}">${fmt(it.prize_value)} TON</div>
        </div>
      `).join('');
    } catch (err) {
      list.innerHTML = `<div class="muted">${esc(err.message)}</div>`;
    }
  },
};
