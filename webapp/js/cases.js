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
    if (!badge || !free) return;
    if (free.available) {
      badge.textContent = '🎁 Бесплатный кейс доступен';
      badge.className = 'badge';
    } else {
      badge.textContent = `⏳ Через ${fmtDuration(free.seconds_left)}`;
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
        ${c.is_free ? '<span class="tag-free">FREE</span>' : `<span class="tag-price">${fmt(c.price)} TON</span>`}
        ${c.image ? `<img src="${esc(c.image)}" alt="${esc(c.name)}" loading="lazy">` : ''}
        <div class="case-info">
          <h3>${esc(c.name)}</h3>
          ${c.description ? `<p class="case-desc">${esc(c.description)}</p>` : ''}
          <div class="case-price-line ${c.is_free ? 'free' : ''}">
            ${c.is_free ? 'БЕСПЛАТНО' : fmt(c.price) + ' TON'}
          </div>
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

    // The rolling track shows the possible drops — but the pictures stay
    // hidden so the case keeps its mystery.
    const track = document.getElementById('caseTrack');
    track.innerHTML = '<div class="case-marker"></div>';
    for (const item of (c.items || []).slice(0, 8)) {
      const d = document.createElement('div');
      d.className = 'case-item';
      d.innerHTML = '<span class="case-item-hidden">?</span>';
      d.title = item.name;
      track.appendChild(d);
    }

    // What is inside the case: the names, no percentages.
    const preview = document.getElementById('modalRollPreview');
    preview.innerHTML = '';
    for (const item of (c.items || [])) {
      if (item.chance <= 0) continue;
      const d = document.createElement('div');
      d.className = 'roll-item roll-item-name';
      d.innerHTML = `<span class="roll-item-hidden">?</span><span class="roll-item-label">${esc(item.name)}</span>`;
      d.title = `${item.name} — ${fmt(item.value)} TON`;
      preview.appendChild(d);
    }

    const btn = document.getElementById('modalOpenBtn');
    btn.textContent = c.is_free ? 'Открыть бесплатно' : `Открыть за ${fmt(c.price)} TON`;
    btn.dataset.slug = c.slug;

    // Drop chances are not shown to players — only the description and the
    // list of possible drops.
    document.getElementById('modalCaseHint').textContent =
      'В кейсе: ' + (c.items || [])
        .filter(i => i.chance > 0)
        .map(i => i.name)
        .join(' · ');

    const desc = document.getElementById('modalCaseDesc');
    if (desc) desc.textContent = c.description || '';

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

    // Roll animation over the track.
    const track = document.getElementById('caseTrack');
    const items = [...track.querySelectorAll('.case-item')];
    items.forEach(i => i.classList.add('rolling'));

    const preview = document.getElementById('modalRollPreview');
    [...preview.querySelectorAll('.roll-item')].forEach(i => i.classList.add('rolling'));

    await new Promise(r => setTimeout(r, 1200));

    try {
      const res = await API.openCase(slug);
      items.forEach(i => i.classList.remove('rolling'));
      [...preview.querySelectorAll('.roll-item')].forEach(i => i.classList.remove('rolling'));

      // Highlight the winning tile.
      const p = res.prize;
      const winner = (c.items || []).findIndex(i => i.name === p.name);
      if (winner >= 0 && preview.children[winner]) {
        preview.children[winner].classList.add('won');
      }

      setTimeout(() => {
        closeModal('caseModal');
        App.updateBalance(res.balance);
        Win.show(p, res.case);
        if (tg) tg.HapticFeedback.notificationOccurred('success');
      }, 500);

      await this.load();
      await Profile.loadHistory();
    } catch (err) {
      items.forEach(i => i.classList.remove('rolling'));
      [...preview.querySelectorAll('.roll-item')].forEach(i => i.classList.remove('rolling'));
      btn.disabled = false;
      btn.textContent = originalText;
      toast(err.message || 'Ошибка', 'error');
      if (tg) tg.HapticFeedback.notificationOccurred('error');
    }
  },
};

/* ================= Win overlay ================= */
const Win = {
  show(prize, caseInfo) {
    // "rare" is decided by the server (is_rare) — fall back to a ratio
    // against the price that was paid when the flag is missing.
    const price = Number((caseInfo && caseInfo.price) || 0);
    const ratio = price > 0 ? prize.value / price : prize.value;
    const rare = prize.is_rare !== undefined ? prize.is_rare : ratio >= 3;
    const el = document.getElementById('winEmoji');
    if (prize.image) {
      el.innerHTML = `<img src="${esc(prize.image)}" alt="${esc(prize.name)}">`;
    } else {
      el.textContent = prize.emoji || '🎉';
    }
    document.getElementById('winTitle').textContent = prize.name || 'Поздравляем!';
    const v = document.getElementById('winValue');
    v.textContent = (prize.value >= 0 ? '+' : '') + fmt(prize.value) + ' TON';
    v.className = 'win-value' + (prize.value < 0 ? ' loss' : '');
    openModal('winOverlay');
    if (tg && rare) tg.HapticFeedback.impactOccurred('heavy');
  },
};
