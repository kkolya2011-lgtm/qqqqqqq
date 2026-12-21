/* ================= Admin panel ================= */
const Admin = {
  editing: null,

  // TON amounts are fractional, so keep up to 4 decimals
  num(v, fallback = 0) {
    const n = Number(v);
    return Number.isFinite(n) ? Math.round(n * 10000) / 10000 : fallback;
  },

  async load() {
    await this.loadStats();
    await this.loadCases();
    await this.loadDrops();
    await this.loadDeposits();
    await this.loadPromos();
    await this.loadBroadcasts();
    await this.loadSettings();
  },

  async loadBroadcasts() {
    const box = document.getElementById('adminBroadcasts');
    const count = document.getElementById('broadcastCount');
    const btn = document.getElementById('broadcastSend');
    if (!box) return;

    if (btn && !btn.dataset.bound) {
      btn.dataset.bound = '1';
      btn.onclick = () => this.sendBroadcast();
    }

    try {
      const d = await API.adminBroadcasts();
      if (count) count.textContent = `Получателей: ${fmt(d.recipients)}`;
      const rows = d.broadcasts || [];
      box.innerHTML = rows.length
        ? rows.map(b => `
          <div class="item-row">
            <div class="history-left">
              <div class="history-name">${esc(b.text.slice(0, 90))}${b.text.length > 90 ? '…' : ''}</div>
              <div class="history-date">${b.created_at ? new Date(b.created_at).toLocaleString('ru-RU') : ''}</div>
            </div>
            <div class="muted">доставлено ${fmt(b.sent)} из ${fmt(b.total)}</div>
          </div>`).join('')
        : '<div class="muted">Рассылок пока не было</div>';
    } catch (e) {
      box.innerHTML = `<div class="muted">${esc(e.message || 'Не удалось загрузить рассылки')}</div>`;
    }
  },

  async sendBroadcast() {
    const ta = document.getElementById('broadcastText');
    const btn = document.getElementById('broadcastSend');
    const text = (ta.value || '').trim();
    if (!text) { toast('Введите текст рассылки', 'error'); return; }

    if (!confirm(`Отправить это сообщение всем игрокам?\n\n${text.slice(0, 200)}`)) {
      return;
    }

    btn.disabled = true;
    btn.textContent = 'Отправляем…';
    try {
      const res = await API.adminSendBroadcast(text);
      toast(`Отправлено: ${res.sent} из ${res.total}`, 'success');
      ta.value = '';
      await this.loadBroadcasts();
    } catch (e) {
      toast(e.message || 'Ошибка рассылки', 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Отправить всем';
    }
  },

  async loadStats() {
    const grid = document.getElementById('adminStats');
    try {
      const d = await API.adminDashboard();
      const u = d.users, m = d.money, a = d.activity;
      grid.innerHTML = `
        <div class="stat-card">
          <div class="stat-label">Пользователей</div>
          <div class="stat-value">${fmt(u.total)}</div>
          <div class="muted">+${fmt(u.new_24h)} за 24ч</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">В игре</div>
          <div class="stat-value gold">${fmt(m.total_balance)}</div>
          <div class="muted">TON на балансах</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Поставлено</div>
          <div class="stat-value">${fmt(m.total_wagered)}</div>
          <div class="muted">TON</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Выиграно</div>
          <div class="stat-value">${fmt(m.total_won)}</div>
          <div class="muted">TON</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Прибыль казино</div>
          <div class="stat-value ${m.house_profit >= 0 ? 'positive' : 'negative'}">${fmt(m.house_profit)}</div>
          <div class="muted">за всё время</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Прибыль за 24ч</div>
          <div class="stat-value ${m.profit_24h >= 0 ? 'positive' : 'negative'}">${fmt(m.profit_24h)}</div>
          <div class="muted">TON</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Открыто кейсов</div>
          <div class="stat-value">${fmt(a.cases_opened)}</div>
          <div class="muted">всего</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Заявок на вывод</div>
          <div class="stat-value ${a.pending_withdrawals > 0 ? 'negative' : ''}">${fmt(a.pending_withdrawals)}</div>
          <div class="muted">ожидают</div>
        </div>
      `;
    } catch (err) {
      grid.innerHTML = `<div class="muted">${esc(err.message)}</div>`;
    }
  },

  async search() {
    const q = document.getElementById('adminSearch').value.trim();
    const box = document.getElementById('adminSearchResults');
    if (!q) { box.innerHTML = ''; return; }
    box.innerHTML = '<div class="muted">Поиск…</div>';
    try {
      const res = await API.adminSearchUsers(q);
      const users = res.users || [];
      if (!users.length) { box.innerHTML = '<div class="muted">Никого не найдено</div>'; return; }
      box.innerHTML = users.map(u => `
        <div class="user-row">
          <div class="user-info">
            <div class="user-name">${esc(u.username ? '@' + u.username : (u.first_name || 'Игрок'))}
              ${u.is_banned ? '<span class="badge-banned">БАН</span>' : ''}</div>
            <div class="user-sub">ID ${u.telegram_id} · баланс ${fmt(u.balance)} TON · выиграл ${fmt(u.total_won)}</div>
          </div>
          <div class="user-actions">
            <button class="btn btn-secondary btn-sm" data-user="${u.id}" data-act="give">+TON</button>
            <button class="btn btn-secondary btn-sm" data-user="${u.id}" data-act="take">−TON</button>
            <button class="btn ${u.is_banned ? 'btn-green' : 'btn-red'} btn-sm" data-user="${u.id}" data-act="ban">
              ${u.is_banned ? 'Разбан' : 'Бан'}</button>
          </div>
        </div>
      `).join('');

      box.querySelectorAll('[data-act]').forEach(btn => {
        btn.onclick = () => this.userAction(btn.dataset.user, btn.dataset.act);
      });
    } catch (err) {
      box.innerHTML = `<div class="muted">${esc(err.message)}</div>`;
    }
  },

  async userAction(userId, act) {
    try {
      if (act === 'give' || act === 'take') {
        const raw = prompt(act === 'give' ? 'Сколько TON начислить?' : 'Сколько TON списать?');
        if (raw === null) return;
        // TON amounts are fractional, so keep up to 4 decimals
        const amount = Math.round(Number(raw) * 10000) / 10000;
        if (!Number.isFinite(amount) || amount <= 0) { toast('Некорректная сумма', 'error'); return; }
        await API.adminBalance(userId, act === 'give' ? amount : -amount);
        toast(act === 'give' ? `Начислено ${amount} TON` : `Списано ${amount} TON`, 'ok');
      } else if (act === 'ban') {
        const u = await API.adminUser(userId);
        if (!u.is_banned) {
          const reason = prompt('Причина бана:', 'Нарушение правил') || 'Нарушение правил';
          await API.adminBan(userId, true, reason);
          toast('Пользователь забанен', 'ok');
        } else {
          await API.adminBan(userId, false, '');
          toast('Пользователь разбанен', 'ok');
        }
      }
      await this.search();
      await this.loadStats();
    } catch (err) {
      toast(err.message || 'Ошибка', 'error');
    }
  },

  async loadCases() {
    const box = document.getElementById('adminCases');
    try {
      const res = await API.adminCases();
      const cases = res.cases || [];
      box.innerHTML = cases.map(c => `
        <div class="case-row">
          <div class="user-info">
            <div class="user-name">${c.emoji} ${esc(c.name)} ${c.is_free ? '<span class="tag-free" style="position:static">FREE</span>' : ''}</div>
            <div class="user-sub">${esc(c.slug)} · ${fmt(c.price)} TON · ${c.items.length} предметов · ${c.is_active ? 'активен' : 'выключен'}</div>
            <div class="user-sub">Шансы: ${(c.items || []).map(i => i.chance + '%').join(' / ')}</div>
          </div>
          <div class="user-actions">
            <button class="btn btn-secondary btn-sm" data-case-edit='${esc(JSON.stringify(c))}'>✏️</button>
          </div>
        </div>
      `).join('');
      box.querySelectorAll('[data-case-edit]').forEach(b => {
        b.onclick = () => this.editCase(JSON.parse(b.dataset.caseEdit));
      });
    } catch (err) {
      box.innerHTML = `<div class="muted">${esc(err.message)}</div>`;
    }
  },

  editCase(c) {
    this.editing = { type: 'case', data: c || null };
    const form = document.getElementById('editForm');
    const d = c || { slug: '', name: '', description: '', price: 0, emoji: '🎁', image: '', is_free: false, is_active: true, items: [] };
    form.innerHTML = `
      <div class="full"><label>Название</label><input id="fName" value="${esc(d.name)}"></div>
      <div class="full"><label>Slug (латиница)</label><input id="fSlug" value="${esc(d.slug)}"></div>
      <div><label>Цена (TON)</label><input id="fPrice" type="number" value="${d.price}"></div>
      <div><label>Эмодзи</label><input id="fEmoji" value="${esc(d.emoji || '🎁')}"></div>
      <div class="full"><label>Описание</label><input id="fDesc" value="${esc(d.description || '')}"></div>
      <div class="full"><label>URL картинки кейса</label><input id="fImage" value="${esc(d.image || '')}"></div>
      <div class="full" style="display:flex;gap:14px;align-items:center">
        <label style="margin:0"><input type="checkbox" id="fFree" style="width:auto" ${d.is_free ? 'checked' : ''}> Бесплатный кейс</label>
        <label style="margin:0"><input type="checkbox" id="fActive" style="width:auto" ${d.is_active ? 'checked' : ''}> Активен</label>
      </div>
      <div class="items-editor" id="fItems">
        <label>Предметы (шанс в %)</label>
        ${(d.items || []).map((i, idx) => `
          <div class="item-row">
            <input placeholder="Название" value="${esc(i.name)}" data-ii="${idx}" data-f="name">
            <input placeholder="Эмодзи" value="${esc(i.emoji || '')}" data-ii="${idx}" data-f="emoji">
            <input placeholder="Цена" type="number" value="${i.value}" data-ii="${idx}" data-f="value">
            <input placeholder="Шанс %" type="number" step="0.1" value="${i.chance}" data-ii="${idx}" data-f="chance">
            <input placeholder="URL картинки" value="${esc(i.image || '')}" data-ii="${idx}" data-f="image">
            <button class="item-del" data-del="${idx}">✕</button>
          </div>`).join('')}
        <button class="btn btn-secondary btn-sm add-item-btn" id="fAddItem">+ предмет</button>
      </div>
    `;
    document.getElementById('fAddItem').onclick = () => this.addItemRow();
    form.querySelectorAll('[data-del]').forEach(b => {
      b.onclick = () => {
        const row = form.querySelector(`[data-ii="${b.dataset.del}"]`).closest('.item-row');
        row.remove();
      };
    });
    document.getElementById('editTitle').textContent = c ? 'Редактировать кейс' : 'Новый кейс';
    openModal('editModal');
  },

  addItemRow() {
    const box = document.getElementById('fItems');
    const idx = box.querySelectorAll('.item-row').length;
    const row = document.createElement('div');
    row.className = 'item-row';
    row.innerHTML = `
      <input placeholder="Название" data-ii="${idx}" data-f="name">
      <input placeholder="Эмодзи" data-ii="${idx}" data-f="emoji">
      <input placeholder="Цена" type="number" data-ii="${idx}" data-f="value">
      <input placeholder="Шанс %" type="number" step="0.1" data-ii="${idx}" data-f="chance">
      <input placeholder="URL картинки" data-ii="${idx}" data-f="image">
      <button class="item-del" data-del="${idx}">✕</button>`;
    box.insertBefore(row, document.getElementById('fAddItem'));
    row.querySelector('[data-del]').onclick = () => row.remove();
  },

  async saveCase() {
    const form = document.getElementById('editForm');
    const rows = [...form.querySelectorAll('.item-row')];
    const items = rows.map(r => {
      const get = f => r.querySelector(`[data-f="${f}"]`).value;
      return {
        name: get('name') || 'Приз',
        emoji: get('emoji') || '🎁',
        image: get('image') || null,
        value: Math.max(0, Math.floor(Number(get('value')) || 0)),
        chance: Math.max(0.01, Number(get('chance')) || 1),
        is_rare: false,
      };
    }).filter(i => i.name);

    const payload = {
      slug: (document.getElementById('fSlug').value || '').trim().toLowerCase(),
      name: document.getElementById('fName').value || 'Кейс',
      description: document.getElementById('fDesc').value || '',
      price: Math.max(0, Math.floor(Number(document.getElementById('fPrice').value) || 0)),
      emoji: document.getElementById('fEmoji').value || '🎁',
      image: document.getElementById('fImage').value || null,
      is_free: document.getElementById('fFree').checked,
      is_active: document.getElementById('fActive').checked,
      sort_order: 0,
      items,
    };
    if (!payload.slug) { toast('Укажи slug', 'error'); return; }

    try {
      await API.adminSaveCase(payload);
      closeModal('editModal');
      toast('Кейс сохранён', 'ok');
      await this.loadCases();
      await Cases.load();
    } catch (err) {
      toast(err.message || 'Ошибка', 'error');
    }
  },

  async loadDrops() {
    const box = document.getElementById('adminDrops');
    try {
      const res = await API.adminDrops();
      const drops = res.drops || [];
      box.innerHTML = drops.map(d => `
        <div class="drop-row">
          <div class="user-info">
            <div class="user-name">${d.emoji} ${esc(d.name)}</div>
            <div class="user-sub">${fmt(d.value)} TON · шанс ${d.chance}% · ${d.tier}</div>
          </div>
          <div class="user-actions">
            <button class="btn btn-secondary btn-sm" data-drop-edit='${esc(JSON.stringify(d))}'>✏️</button>
            <button class="btn btn-red btn-sm" data-drop-del="${d.id}">🗑</button>
          </div>
        </div>
      `).join('');

      box.querySelectorAll('[data-drop-edit]').forEach(b => {
        b.onclick = () => this.editDrop(JSON.parse(b.dataset.dropEdit));
      });
      box.querySelectorAll('[data-drop-del]').forEach(b => {
        b.onclick = async () => {
          if (!confirm('Удалить дроп?')) return;
          try {
            await API.adminDeleteDrop(Number(b.dataset.dropDel));
            toast('Удалено', 'ok');
            await this.loadDrops();
          } catch (err) { toast(err.message, 'error'); }
        };
      });
    } catch (err) {
      box.innerHTML = `<div class="muted">${esc(err.message)}</div>`;
    }
  },

  editDrop(d) {
    const drop = d || { name: '', emoji: '🗑', image: '', value: 0, chance: 10, tier: 'common', is_active: true };
    const form = document.getElementById('editForm');
    form.innerHTML = `
      <div class="full"><label>Название</label><input id="dName" value="${esc(drop.name)}"></div>
      <div><label>Эмодзи</label><input id="dEmoji" value="${esc(drop.emoji)}"></div>
      <div><label>Цена (TON)</label><input id="dValue" type="number" value="${drop.value}"></div>
      <div><label>Шанс (%)</label><input id="dChance" type="number" step="0.1" value="${drop.chance}"></div>
      <div class="full"><label>URL картинки</label><input id="dImage" value="${esc(drop.image || '')}"></div>
      <div><label>Тир</label>
        <select id="dTier">
          <option value="trash" ${drop.tier==='trash'?'selected':''}>trash</option>
          <option value="common" ${drop.tier==='common'?'selected':''}>common</option>
          <option value="rare" ${drop.tier==='rare'?'selected':''}>rare</option>
          <option value="epic" ${drop.tier==='epic'?'selected':''}>epic</option>
          <option value="legend" ${drop.tier==='legend'?'selected':''}>legend</option>
        </select>
      </div>
      <div class="full"><label style="display:flex;gap:10px;align-items:center;margin:0">
        <input type="checkbox" id="dActive" style="width:auto" ${drop.is_active?'checked':''}> Активен</label></div>
    `;
    document.getElementById('editTitle').textContent = d ? 'Редактировать дроп' : 'Новый дроп';
    this.editing = { type: 'drop', data: d };
    openModal('editModal');
  },

  async saveDrop() {
    const payload = {
      name: document.getElementById('dName').value || 'Дроп',
      emoji: document.getElementById('dEmoji').value || '🗑',
      image: document.getElementById('dImage').value || null,
      value: Math.max(0, Math.floor(Number(document.getElementById('dValue').value) || 0)),
      chance: Math.max(0.01, Number(document.getElementById('dChance').value) || 1),
      tier: document.getElementById('dTier').value,
      is_active: document.getElementById('dActive').checked,
    };
    try {
      await API.adminSaveDrop(payload);
      closeModal('editModal');
      toast('Дроп сохранён', 'ok');
      await this.loadDrops();
    } catch (err) {
      toast(err.message || 'Ошибка', 'error');
    }
  },

  async loadDeposits() {
    const box = document.getElementById('adminDeposits');
    if (!box) return;
    try {
      const d = await API.adminDeposits();
      const rows = d.deposits || [];
      if (!rows.length) {
        box.innerHTML = '<div class="muted">Пока пусто</div>';
        return;
      }
      box.innerHTML = rows.map(r => {
        const paid = r.currency === 'RUB' ? `${fmt(r.paid_amount)} ₽`
          : r.currency === 'STAR' ? `${fmt(r.paid_amount)} ⭐`
          : r.currency === 'GRAM' ? `${fmt(r.paid_amount)} 💠`
          : `${fmt(r.paid_amount)} TON`;
        const cls = r.status === 'credited' ? 'ok' : (r.status === 'rejected' ? 'bad' : 'wait');
        const statusText = { pending: '⏳ ожидает', credited: '✅ зачислено', rejected: '❌ отклонено' }[r.status] || r.status;
        const actions = r.status === 'pending' ? `
          <button class="btn btn-primary btn-sm" data-depok="${r.id}">Зачислить</button>
          <button class="btn btn-secondary btn-sm" data-depno="${r.id}">Отклонить</button>` : '';
        return `<div class="user-row">
          <div class="user-info">
            <div class="user-name">${esc(r.method_title)} · ${fmt(r.amount)} TON</div>
            <div class="user-sub">${esc(paid)} · ID ${r.telegram_id ?? '—'} ${r.username ? '@' + esc(r.username) : ''}</div>
          </div>
          <div class="user-actions">
            <span class="hist-status ${cls}">${statusText}</span>
            ${actions}
          </div>
        </div>`;
      }).join('');
      box.querySelectorAll('[data-depok]').forEach(b => {
        b.onclick = async () => {
          try {
            await API.adminApproveDeposit(b.dataset.depok);
            toast('Пополнение зачислено', 'ok');
            this.loadDeposits();
          } catch (err) { toast(err.message || 'Ошибка', 'error'); }
        };
      });
      box.querySelectorAll('[data-depno]').forEach(b => {
        b.onclick = async () => {
          try {
            await API.adminRejectDeposit(b.dataset.depno);
            toast('Пополнение отклонено', 'ok');
            this.loadDeposits();
          } catch (err) { toast(err.message || 'Ошибка', 'error'); }
        };
      });
    } catch (err) {
      box.innerHTML = '<div class="muted">Не удалось загрузить</div>';
    }
  },

  async loadPromos() {
    const box = document.getElementById('adminPromos');
    if (!box) return;
    try {
      const d = await API.adminPromos();
      const rows = d.promos || [];
      if (!rows.length) {
        box.innerHTML = '<div class="muted">Пока пусто</div>';
        return;
      }
      const stateText = {
        active: '✅ активен',
        off: '⛔ выключен',
        expired: '⌛ истёк',
        used_up: '📦 исчерпан',
      };
      box.innerHTML = rows.map(p => {
        const limit = p.max_uses ? `${p.uses} / ${p.max_uses}` : `${p.uses} / ∞`;
        const expires = p.expires_at ? fmtTime(p.expires_at) : 'бессрочно';
        const state = stateText[p.state] || p.state;
        return `<div class="user-row">
          <div class="user-info">
            <div class="user-name">${esc(p.code)} · ${fmt(p.amount)} TON</div>
            <div class="user-sub">Использовано: ${limit} · до: ${expires} · ${state}</div>
          </div>
          <div class="user-actions">
            <button class="btn ${p.is_active ? 'btn-red' : 'btn-green'} btn-sm" data-promo-toggle="${p.id}">
              ${p.is_active ? 'Выключить' : 'Включить'}
            </button>
          </div>
        </div>`;
      }).join('');
      box.querySelectorAll('[data-promo-toggle]').forEach(b => {
        b.onclick = async () => {
          try {
            await API.adminTogglePromo(Number(b.dataset.promoToggle));
            toast('Промокод обновлён', 'ok');
            await this.loadPromos();
          } catch (err) { toast(err.message || 'Ошибка', 'error'); }
        };
      });
    } catch (err) {
      box.innerHTML = '<div class="muted">Не удалось загрузить</div>';
    }
  },

  async createPromo() {
    const code = (document.getElementById('promoAdminCode').value || '').trim().toUpperCase();
    const amount = Number(document.getElementById('promoAdminAmount').value);
    const maxUses = Math.max(0, Math.floor(Number(document.getElementById('promoAdminUses').value) || 0));
    const validDays = Math.max(0, Math.floor(Number(document.getElementById('promoAdminDays').value) || 0));

    if (!code) { toast('Укажите код промокода', 'error'); return; }
    if (!Number.isFinite(amount) || amount <= 0) { toast('Укажите сумму в TON', 'error'); return; }

    try {
      await API.adminCreatePromo({
        code, amount, max_uses: maxUses, valid_days: validDays, is_active: true,
      });
      toast(`Промокод ${code} создан`, 'ok');
      document.getElementById('promoAdminCode').value = '';
      document.getElementById('promoAdminAmount').value = '';
      document.getElementById('promoAdminUses').value = '';
      document.getElementById('promoAdminDays').value = '';
      await this.loadPromos();
    } catch (err) {
      toast(err.message || 'Ошибка', 'error');
    }
  },

  async loadSettings() {
    try {
      const s = await API.adminSettings();
      const defs = [
        ['house_edge', 'House edge (0.04 = 4%)'],
        ['min_bet', 'Мин. ставка'],
        ['max_bet', 'Макс. ставка'],
        ['free_case_cooldown_hours', 'Кулдаун бесплатного кейса (часы)'],
      ];
      box.innerHTML = defs.map(([k, label]) => `
        <div class="setting-row">
          <div class="user-info"><div class="user-name">${label}</div>
          <div class="user-sub">${k}</div></div>
          <div class="user-actions">
            <input style="width:110px" data-set="${k}" value="${esc(s[k] || '')}">
            <button class="btn btn-primary btn-sm" data-setsave="${k}">💾</button>
          </div>
        </div>
      `).join('');
      box.querySelectorAll('[data-setsave]').forEach(b => {
        b.onclick = async () => {
          const key = b.dataset.setsave;
          const inp = box.querySelector(`[data-set="${key}"]`);
          try {
            await API.adminSetSetting(key, inp.value);
            toast('Сохранено', 'ok');
          } catch (err) { toast(err.message, 'error'); }
        };
      });
    } catch (err) {
      box.innerHTML = `<div class="muted">${esc(err.message)}</div>`;
    }
  },
};
