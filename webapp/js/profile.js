/* ================= Profile: referral, promo, inventory, history ================= */
const Profile = {
  async load() {
    await this.loadReferral();
    await this.loadHistory();
  },

  async loadReferral() {
    const linkEl = document.getElementById('refLink');
    const statsEl = document.getElementById('refStats');
    try {
      const res = await API.referral();
      linkEl.textContent = res.link;
      statsEl.textContent =
        `Приглашено: ${res.invited} · Заработано с рефов: ${fmt(res.earned)} TON`;
      linkEl.dataset.link = res.link;
    } catch (err) {
      linkEl.textContent = 'Недоступно';
      statsEl.textContent = err.message || '';
    }
  },

  async loadHistory() {
    const list = document.getElementById('historyList');
    if (!list) return;
    try {
      const res = await API.history();
      const items = res.items || [];
      if (!items.length) {
        list.innerHTML = '<div class="muted" style="text-align:center;padding:20px">Пока пусто. Открой кейс! 🎁</div>';
        return;
      }
      list.innerHTML = items.map(it => `
        <div class="history-item">
          <div class="history-left">
            <span class="history-emoji">${it.prize_image ? `<img src="${esc(it.prize_image)}" alt="">` : '🎁'}</span>
            <div>
              <div class="history-name">${esc(it.prize_name)}</div>
              <div class="history-date">${fmtTime(it.created_at)} · ${fmt(it.price_paid)} TON</div>
            </div>
          </div>
          <div class="history-value ${it.prize_value > 0 ? '' : 'zero'}">${fmt(it.prize_value)} TON</div>
        </div>
      `).join('');
    } catch (err) {
      list.innerHTML = `<div class="muted">${esc(err.message)}</div>`;
    }
  },

  async loadInventory() {
    const box = document.getElementById('invList');
    box.innerHTML = 'Загрузка...';
    try {
      const res = await API.inventory();
      const items = res.items || [];
      if (!items.length) {
        box.innerHTML = '<div class="muted" style="padding:20px;text-align:center">Инвентарь пуст</div>';
        return;
      }
      box.innerHTML = items.map(it => `
        <div class="inv-item">
          <div class="history-left">
            <span class="history-emoji">${it.image ? `<img src="${esc(it.image)}" alt="">` : esc(it.emoji)}</span>
            <div>
              <div class="history-name">${esc(it.name)}</div>
              <div class="history-date">×${it.count} · ${fmt(it.value)} TON</div>
            </div>
          </div>
          <div class="inv-actions">
            <button class="btn btn-secondary btn-sm" data-sell="${it.ids[0]}">Продать</button>
            ${it.sell_only
              ? `<span class="inv-tag">только продажа</span>`
              : `<button class="btn btn-primary btn-sm" data-withdraw="${it.ids[0]}">Вывести</button>`}
          </div>
        </div>
      `).join('');

      box.querySelectorAll('[data-sell]').forEach(b => {
        b.onclick = () => this.sellItem(b.dataset.sell);
      });
      box.querySelectorAll('[data-withdraw]').forEach(b => {
        b.onclick = () => this.withdrawItem(b.dataset.withdraw);
      });
    } catch (err) {
      box.innerHTML = `<div class="muted">${esc(err.message)}</div>`;
    }
  },

  async sellItem(itemId) {
    if (!confirm('Продать этот подарок за TON?')) return;
    try {
      const res = await API.sellInventoryItem(itemId);
      toast(`${res.name} продан за ${fmt(res.value)} TON`, 'ok');
      await this.loadInventory();
      await App.loadMe();
    } catch (err) {
      toast(err.message || 'Не удалось продать', 'error');
    }
  },

  async withdrawItem(itemId) {
    if (!confirm('Вывести подарок? Он пропадёт из инвентаря, пока его не отправят.')) return;
    try {
      const res = await API.withdrawInventoryItem(itemId);
      toast(`${res.name} — заявка на вывод отправлена`, 'ok');
      await this.loadInventory();
    } catch (err) {
      toast(err.message || 'Не удалось вывести', 'error');
    }
  },

  async redeemPromo() {
    const input = document.getElementById('promoCode');
    const code = input.value.trim();
    if (!code) { toast('Введите промокод', 'error'); return; }
    try {
      const res = await API.promo(code);
      if (res.ok) {
        toast(`Промокод активирован! +${fmt(res.amount)} TON`, 'ok');
        input.value = '';
        App.updateBalance(res.balance);
      } else {
        toast(res.error || 'Промокод не найден', 'error');
      }
    } catch (err) {
      toast(err.message || 'Ошибка', 'error');
    }
  },
};
