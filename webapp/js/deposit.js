/* ================= Deposit / top-up ================= */
const Deposit = {
  methods: [],
  selected: null,
  pending: null,

  async load() {
    try {
      const d = await API.depositMethods();
      this.methods = d.methods || [];
      this.min = d.min;
      this.max = d.max;
    } catch (e) {
      toast('Не удалось загрузить способы пополнения', 'error');
      return;
    }
    this.renderMethods();
    this.renderHistory();
  },

  renderMethods() {
    const grid = document.getElementById('depMethods');
    grid.innerHTML = '';
    const icons = { stars: '⭐', sbp: '🏦', ton: '🪙' };
    for (const m of this.methods) {
      const el = document.createElement('button');
      el.className = 'dep-method';
      el.dataset.method = m.id;
      const rate = m.id === 'sbp'
        ? `1 TON = ${fmt(m.rate_per_ton_rub)} ₽`
        : (m.rate_per_ton ? `1 ${m.currency === 'STAR' ? '⭐' : '💠'} = ${fmt(m.rate_per_ton)} TON` : '1 TON = 1 TON');
      el.innerHTML = `
        <span class="dep-method-icon">${icons[m.id] || '💳'}</span>
        <span class="dep-method-title">${esc(m.title)}</span>
        <span class="dep-method-rate">${rate}</span>
        <span class="dep-method-min">от ${fmt(m.min)} ${this.unit(m)}</span>
        ${m.bonus_percent > 0 ? `<span class="dep-method-bonus">+${fmt(m.bonus_percent)}%</span>` : ''}
      `;
      el.onclick = () => this.pick(m);
      grid.appendChild(el);
    }
  },

  // The currency the player types in for a given method.
  unit(m) {
    return m.currency === 'RUB' ? '₽' : (m.currency === 'STAR' ? '⭐' : 'TON');
  },

  pick(m) {
    this.selected = m;
    document.querySelectorAll('.dep-method').forEach(el => {
      el.classList.toggle('active', el.dataset.method === m.id);
    });
    const form = document.getElementById('depForm');
    form.style.display = '';
    document.getElementById('depPay').style.display = 'none';
    document.getElementById('depFormTitle').textContent = `Пополнение через ${m.title}`;

    // The amount is typed in the currency that is actually paid.
    const inp = document.getElementById('depAmount');
    inp.min = m.min;
    inp.max = m.max;
    inp.step = m.currency === 'TON' ? '0.1' : '1';
    inp.value = m.min;
    inp.focus();

    this.updateRate();
    inp.oninput = () => this.updateRate();
  },

  // How many TON the typed amount is worth.
  amountTon(m, value) {
    if (m.id === 'sbp') return Number(value) / m.rate_per_ton_rub;
    if (m.id === 'stars') return Number(value) * m.rate_per_ton;
    return Number(value);
  },

  updateRate() {
    const m = this.selected;
    if (!m) return;
    const amount = Number(document.getElementById('depAmount').value || 0);
    const el = document.getElementById('depRate');
    if (!amount || amount <= 0) { el.textContent = ''; return; }
    const ton = this.amountTon(m, amount);
    const unit = this.unit(m);
    el.innerHTML = `К оплате: <b>${fmt(amount)} ${unit}</b> · начислим <b>${fmt(ton)} TON</b>`;
  },

  async submit() {
    const m = this.selected;
    if (!m) { toast('Выберите способ пополнения', 'error'); return; }
    const amount = Number(document.getElementById('depAmount').value || 0);
    if (!amount || amount <= 0) { toast('Введите сумму', 'error'); return; }
    if (amount < m.min) {
      toast(`Минимальная сумма: ${fmt(m.min)} ${this.unit(m)}`, 'error');
      return;
    }

    const btn = document.getElementById('depSubmit');
    btn.disabled = true;
    btn.textContent = 'СОЗДАЁМ...';
    try {
      // The server works in TON, the player types in their own currency.
      const d = await API.createDeposit(m.id, this.amountTon(m, amount));
      this.pending = d;
      this.showPayment(d);
      this.renderHistory();
    } catch (e) {
      toast(e.message || 'Ошибка пополнения', 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = 'ПОПОЛНИТЬ';
    }
  },

  showPayment(d) {
    const box = document.getElementById('depPay');
    box.style.display = '';
    document.getElementById('depForm').style.display = 'none';

    const ins = d.instructions || {};
    const qrWrap = document.getElementById('depQrWrap');
    const qrImg = document.getElementById('depQr');
    const starsBtn = document.getElementById('depStarsBtn');
    const checkBtn = document.getElementById('depCheckBtn');
    const linkBtn = document.getElementById('depLinkBtn');
    const text = document.getElementById('depPayText');

    starsBtn.style.display = 'none';
    linkBtn.style.display = 'none';
    qrWrap.style.display = 'none';
    checkBtn.style.display = 'none';

    if (ins.kind === 'stars_invoice') {
      text.innerHTML = `Оплата <b>${ins.amount} ⭐</b> за <b>${fmt(d.amount_ton)} TON</b>.<br>${esc(ins.note || '')}`;
      starsBtn.style.display = '';
      starsBtn.onclick = () => this.payStars(d);
    } else if (ins.kind === 'sbp_qr') {
      text.innerHTML = `${esc(ins.description)}<br><br><b>Банк:</b> ${esc(ins.bank || '—')}<br><b>Сумма:</b> ${ins.amount} ₽<br><br><span class="muted">${esc(ins.note || '')}</span>`;
      if (ins.qr_payload) {
        qrImg.src = API.qrUrl(ins.qr_payload);
        qrWrap.style.display = '';
      }
      linkBtn.href = ins.qr_payload || '#';
      linkBtn.style.display = ins.qr_payload ? '' : 'none';
      checkBtn.style.display = '';
      checkBtn.onclick = () => this.verifyPayment(d);
    } else {
      text.innerHTML = `${esc(ins.description)}<br><br><span class="muted">${esc(ins.note || '')}</span>`;
      if (ins.wallet) {
        text.innerHTML += `<br><br><b>Кошелёк:</b><br><code>${esc(ins.wallet)}</code>`;
      }
      if (ins.qr_payload) {
        qrImg.src = API.qrUrl(ins.qr_payload);
        qrWrap.style.display = '';
      }
      checkBtn.style.display = '';
      checkBtn.onclick = () => this.verifyPayment(d);
    }
  },

  async verifyPayment(d) {
    const btn = document.getElementById('depCheckBtn');
    btn.disabled = true;
    btn.textContent = 'ПРОВЕРЯЕМ...';
    try {
      const res = await API.verifyDeposit(d.id);
      if (res.credited) {
        toast('Оплата получена, баланс пополнен!', 'ok');
        btn.style.display = 'none';
        this.renderHistory();
        if (typeof App !== 'undefined' && App.loadMe) await App.loadMe();
        else location.reload();
      } else {
        toast(res.detail || 'Платёж пока не найден', 'error');
      }
    } catch (e) {
      toast(e.message || 'Ошибка проверки', 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = '✅ Я ОПЛАТИЛ — ПРОВЕРИТЬ';
    }
  },

  async payStars(d) {
    // Only the bot may send a Telegram invoice, so the server asks Telegram
    // to send it and then the web app opens it.
    const btn = document.getElementById('depStarsBtn');
    btn.disabled = true;
    btn.textContent = 'ОТПРАВЛЯЕМ...';
    try {
      await API.depositInvoice(d.id);
      if (tg && tg.openInvoice) {
        tg.openInvoice(d.id);
      } else {
        toast('Оплата звёздами доступна только внутри Telegram', 'error');
      }
    } catch (e) {
      toast(e.message || 'Не удалось открыть оплату', 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = 'ОПЛАТИТЬ ЗВЁЗДАМИ';
    }
  },

  async renderHistory() {
    const list = document.getElementById('depHistory');
    try {
      const d = await API.myDeposits();
      const rows = d.deposits || [];
      if (!rows.length) {
        list.innerHTML = '<div class="muted">Пока пусто</div>';
        return;
      }
      list.innerHTML = rows.map(r => {
        const cls = r.status === 'credited' ? 'ok' : (r.status === 'rejected' ? 'bad' : 'wait');
        const statusText = { pending: '⏳ ожидает', credited: '✅ зачислено', rejected: '❌ отклонено' }[r.status] || r.status;
        const paid = r.currency === 'RUB' ? `${fmt(r.paid_amount)} ₽`
          : r.currency === 'STAR' ? `${fmt(r.paid_amount)} ⭐`
          : r.currency === 'GRAM' ? `${fmt(r.paid_amount)} 💠`
          : `${fmt(r.paid_amount)} TON`;
        return `<div class="history-row">
          <div>
            <b>${esc(r.method_title)}</b>
            <div class="muted">${esc(paid)} → ${fmt(r.amount)} TON</div>
          </div>
          <span class="hist-status ${cls}">${statusText}</span>
        </div>`;
      }).join('');
    } catch (e) {
      list.innerHTML = '<div class="muted">Не удалось загрузить</div>';
    }
  },
};
