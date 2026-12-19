/* ================= Games module ================= */
const GAME_IMG = {
  shells: '/webapp/img/game-shells.png',
  crane: '/webapp/img/game-crane.png',
  roulette: '/webapp/img/game-roulette.png',
  rocket: '/webapp/img/game-rocket.png',
  mines: '/webapp/img/game-mines.png',
  upgrader: '/webapp/img/game-upgrader.png',
};

const PRIZE_IMG = {
  normal: '/webapp/img/ton.png',
  bear: '/webapp/img/bear.png',
  heart: '/webapp/img/heart.png',
  ring: '/webapp/img/ring.png',
  lamp: '/webapp/img/lamp.png',
  pop: '/webapp/img/pop.png',
  egg: '/webapp/img/egg.png',
  snake: '/webapp/img/snake.png',
  hat: '/webapp/img/hat.png',
  cat: '/webapp/img/cat.png',
  shard: '/webapp/img/shard.png',
};

const Games = {
  list: [],
  active: null,
  state: {},

  async load() {
    const res = await API.games();
    this.list = res.games || [];
    this.minBet = res.min_bet;
    this.maxBet = res.max_bet;
    this.render();
  },

  render() {
    const grid = document.getElementById('gamesGrid');
    grid.innerHTML = '';
    for (const g of this.list) {
      const el = document.createElement('div');
      el.className = 'game-card';
      el.dataset.game = g.id;
      el.innerHTML = `
        <img src="${esc(GAME_IMG[g.id] || '')}" alt="${esc(g.name)}" loading="lazy">
        <h3>${esc(g.name)}</h3>
      `;
      el.onclick = () => this.select(g.id);
      grid.appendChild(el);
    }
  },

  select(id) {
    this.active = id;
    document.querySelectorAll('.game-card').forEach(el =>
      el.classList.toggle('active', el.dataset.game === id));
    this.state = {};
    this.renderStage();
  },

  renderStage() {
    const stage = document.getElementById('gameStage');
    if (!this.active) {
      stage.innerHTML = '<div class="stage-empty">Выбери игру 👆</div>';
      return;
    }
    const builders = {
      shells: () => this.buildShells(),
      crane: () => this.buildCrane(),
      roulette: () => this.buildRoulette(),
      rocket: () => this.buildRocket(),
      mines: () => this.buildMines(),
      upgrader: () => this.buildUpgrader(),
    };
    stage.innerHTML = '';
    (builders[this.active] || (() => ''))();
    stage.querySelectorAll('[data-bet]').forEach(el => { el.value = this.minBet; });
    stage.querySelectorAll('[data-bet-min]').forEach(el => el.onclick = () => this.setBet(el.dataset.betMin));
    stage.querySelectorAll('[data-bet-double]').forEach(el => el.onclick = () => {
      const inp = el.closest('.game-stage').querySelector('[data-bet]');
      inp.value = Math.min(this.maxBet, Math.round(Number(inp.value || 0) * 2 * 10000) / 10000);
    });
    stage.querySelectorAll('[data-bet-half]').forEach(el => el.onclick = () => {
      const inp = el.closest('.game-stage').querySelector('[data-bet]');
      inp.value = Math.max(this.minBet, Math.round(Number(inp.value || 0) / 2 * 10000) / 10000);
    });
    stage.querySelectorAll('[data-bet-max]').forEach(el => el.onclick = () => {
      const inp = el.closest('.game-stage').querySelector('[data-bet]');
      inp.value = this.maxBet;
    });
  },

  setBet(v) {
    const inp = document.querySelector('#gameStage [data-bet]');
    if (inp) inp.value = v;
  },

  betValue() {
    const inp = document.querySelector('#gameStage [data-bet]');
    const v = Number(inp ? inp.value : 0);
    return Number.isFinite(v) ? Math.max(0, Math.round(v * 10000) / 10000) : 0;
  },

  _betBlock() {
    const min = this.minBet ?? 0.05;
    const max = this.maxBet ?? 100;
    const start = Math.max(min, 1);
    return `
      <div class="bet-row">
        <input type="number" data-bet min="${min}" max="${max}" step="0.01" value="${start}" inputmode="decimal">
        <span class="bet-unit">TON</span>
      </div>
      <div class="quick-bets">
        <button class="btn btn-secondary" data-bet-min="${min}">Мин</button>
        <button class="btn btn-secondary" data-bet-half="1">½</button>
        <button class="btn btn-secondary" data-bet-double="1">×2</button>
        <button class="btn btn-secondary" data-bet-max="1">Макс</button>
      </div>
    `;
  },

  /* ---------- НАПЕРСТКИ ---------- */
  buildShells() {
    const stage = document.getElementById('gameStage');
    stage.innerHTML = `
      ${this._betBlock()}
      <div class="shells-stage" id="shellsStage">
        <div class="shell" data-shell="0">🥛</div>
        <div class="shell" data-shell="1">🥛</div>
        <div class="shell" data-shell="2">🥛</div>
      </div>
      <button class="btn btn-primary btn-lg" id="shellsPlay">Играть</button>
      <div class="modal-hint muted">Угадай наперсток с шариком — шанс 2 из 3</div>
    `;

    stage.querySelectorAll('.shell').forEach(sh => {
      sh.onclick = () => {
        if (this.state.started) return;
        stage.querySelectorAll('.shell').forEach(x => x.classList.remove('selected'));
        sh.classList.add('selected');
        this.state.choice = Number(sh.dataset.shell);
      };
    });

    document.getElementById('shellsPlay').onclick = async () => {
      const btn = document.getElementById('shellsPlay');
      const bet = this.betValue();
      if (this.state.choice === undefined) { toast('Выбери наперсток', 'error'); return; }
      btn.disabled = true;
      try {
        await API.startGame('shells', { bet, choice: this.state.choice });
        this.state.started = true;

        const shells = [...document.querySelectorAll('.shell')];
        shells.forEach(s => s.classList.add('shake'));
        await new Promise(r => setTimeout(r, 900));
        shells.forEach(s => s.classList.remove('shake'));

        const reveal = await API.action('shells', 'reveal', { round_id: 0 });
        shells.forEach(s => s.classList.add('revealed'));
        await new Promise(r => setTimeout(r, 400));
        shells[reveal.ball].classList.add('has-ball');
        shells[reveal.ball].innerHTML = '🔴';

        App.updateBalance(reveal.balance);
        Win.show({
          name: reveal.won ? 'Угадал!' : 'Не угадал',
          emoji: reveal.won ? '🎉' : '😔',
          value: reveal.profit,
        });
        this.state.started = false;
        btn.disabled = false;
      } catch (err) {
        toast(err.message || 'Ошибка', 'error');
        btn.disabled = false;
      }
    };
  },

  /* ---------- КРАН ---------- */
  buildCrane() {
    const stage = document.getElementById('gameStage');
    stage.innerHTML = `
      ${this._betBlock()}
      <div class="crane-stage" id="craneStage">
        <div class="crane-rail"></div>
        <div class="crane-arm" id="craneArm" style="height:20px"></div>
        <div class="crane-claw" id="craneClaw" style="left:10%">🦾</div>
        <div class="crane-prizes" id="cranePrizes"></div>
      </div>
      <button class="btn btn-primary btn-lg" id="cranePlay">Запустить кран</button>
      <div class="modal-hint muted">Останови кран на подарке — чем точнее, тем больше выигрыш</div>
    `;

    // The prize positions are decorative; the server decides the real one.
    const prizes = document.getElementById('cranePrizes');
    const slots = [PRIZE_IMG.bear, PRIZE_IMG.heart, PRIZE_IMG.ring, PRIZE_IMG.pop, PRIZE_IMG.egg];
    for (const src of slots) {
      const d = document.createElement('img');
      d.src = src;
      d.alt = '';
      prizes.appendChild(d);
    }

    document.getElementById('cranePlay').onclick = async () => {
      const btn = document.getElementById('cranePlay');
      const bet = this.betValue();
      btn.disabled = true;
      btn.textContent = 'Кран работает…';

      try {
        await API.startGame('crane', { bet });
        const arm = document.getElementById('craneArm');
        const claw = document.getElementById('craneClaw');
        const hiddenX = 10 + Math.random() * 80;

        let x = 10;
        const speed = 9 + Math.random() * 7;
        let dir = 1;
        const started = Date.now();
        let stopped = false;

        const move = () => {
          if (stopped) return;
          x += dir * speed;
          if (x > 90) { x = 90; dir = -1; }
          if (x < 10) { x = 10; dir = 1; }
          claw.style.left = x + '%';
          arm.style.left = x + '%';
          arm.style.height = '50px';
          if (Date.now() - started > 900 + Math.random() * 700) {
            stopped = true;
            claw.style.left = hiddenX + '%';
            arm.style.left = hiddenX + '%';
            finish(hiddenX);
            return;
          }
          requestAnimationFrame(move);
        };
        requestAnimationFrame(move);

        const finish = async (stopX) => {
          await new Promise(r => setTimeout(r, 500));
          try {
            const res = await API.action('crane', 'stop', { round_id: 0, value: (stopX - 10) / 80 });
            App.updateBalance(res.balance);
            Win.show({
              name: `Кран x${res.multiplier}`,
              emoji: res.multiplier >= 1 ? '🎉' : '😔',
              image: res.multiplier >= 2 ? PRIZE_IMG.ring : null,
              value: res.profit,
            });
          } catch (err) {
            toast(err.message || 'Ошибка', 'error');
          }
          btn.disabled = false;
          btn.textContent = 'Запустить кран';
        };
      } catch (err) {
        toast(err.message || 'Ошибка', 'error');
        btn.disabled = false;
        btn.textContent = 'Запустить кран';
      }
    };
  },

  /* ---------- РУЛЕТКА ---------- */
  buildRoulette() {
    const stage = document.getElementById('gameStage');
    stage.innerHTML = `
      ${this._betBlock()}
      <div class="roulette-stage">
        <div class="roulette-wheel-wrap">
          <div class="roulette-pointer">▼</div>
          <div class="roulette-wheel" id="rouletteWheel"><div class="roulette-center"></div></div>
        </div>
        <div class="roulette-result" id="rouletteResult">🎡</div>
      </div>
      <div class="roulette-bets">
        <button class="btn btn-secondary" data-kind="red">🔴 Красное</button>
        <button class="btn btn-secondary" data-kind="black">⚫️ Чёрное</button>
        <button class="btn btn-secondary" data-kind="even">2️⃣ Чёт</button>
        <button class="btn btn-secondary" data-kind="odd">1️⃣ Нечёт</button>
        <button class="btn btn-secondary" data-kind="low">1️⃣ 1-18</button>
        <button class="btn btn-secondary" data-kind="high">2️⃣ 19-36</button>
        <button class="btn btn-secondary" data-kind="zero">0️⃣ Зеро</button>
        <button class="btn btn-secondary" data-kind="number">🔢 Число</button>
      </div>
      <input type="number" id="rouletteNumber" placeholder="Число 0-36" min="0" max="36" style="margin-bottom:10px">
      <button class="btn btn-primary btn-lg" id="rouletteSpin">Крутить</button>
    `;

    stage.querySelectorAll('[data-kind]').forEach(b => {
      b.onclick = () => {
        stage.querySelectorAll('[data-kind]').forEach(x => x.classList.remove('btn-primary'));
        b.classList.add('btn-primary');
        this.state.kind = b.dataset.kind;
      };
    });
    stage.querySelector('[data-kind="red"]').classList.add('btn-primary');
    this.state.kind = 'red';

    document.getElementById('rouletteSpin').onclick = async () => {
      const btn = document.getElementById('rouletteSpin');
      const bet = this.betValue();
      const kind = this.state.kind || 'red';
      const numEl = document.getElementById('rouletteNumber');
      const value = kind === 'number' ? Number(numEl.value) : null;
      if (kind === 'number' && (isNaN(value) || value < 0 || value > 36)) {
        toast('Введи число от 0 до 36', 'error'); return;
      }
      btn.disabled = true;
      const wheel = document.getElementById('rouletteWheel');
      const result = document.getElementById('rouletteResult');
      wheel.classList.remove('spin');
      void wheel.offsetWidth;
      wheel.classList.add('spin');
      result.textContent = '🎡';
      btn.textContent = 'Крутится…';

      try {
        const res = await API.startGame('roulette', { bet, kind, value });
        await new Promise(r => setTimeout(r, 4200));
        const colors = { red: '🔴', black: '⚫️', green: '🟢' };
        result.textContent = colors[res.color];
        result.className = 'roulette-result ' + res.color;
        App.updateBalance(res.balance);
        Win.show({
          name: res.won ? `Выпало ${res.drawn} — выигрыш!` : `Выпало ${res.drawn}`,
          emoji: res.won ? '🎉' : '😔',
          value: res.profit,
        });
        btn.disabled = false;
        btn.textContent = 'Крутить';
      } catch (err) {
        toast(err.message || 'Ошибка', 'error');
        btn.disabled = false;
        btn.textContent = 'Крутить';
      }
    };
  },

  /* ---------- РАКЕТКА ---------- */
  buildRocket() {
    const stage = document.getElementById('gameStage');
    stage.innerHTML = `
      ${this._betBlock()}
      <div class="rocket-stage">
        <div class="rocket-mult" id="rocketMult">x1.00</div>
        <div class="rocket-emoji" id="rocketEmoji">🚀</div>
        <div class="crash-bar-bg">
          <div class="crash-bar-fill" id="rocketMeter" style="width:0%"></div>
          <div class="crash-ship" id="rocketShip" style="left:0%">🚀</div>
        </div>
      </div>
      <button class="btn btn-green btn-lg" id="rocketPlay">Запустить ракету</button>
      <div class="modal-hint muted">Забери выигрыш до взрыва</div>
    `;

    document.getElementById('rocketPlay').onclick = async () => {
      const btn = document.getElementById('rocketPlay');
      const bet = this.betValue();
      btn.disabled = true;
      try {
        await API.startGame('rocket', { bet });
        btn.textContent = 'Забрать (x1.00)';

        const multEl = document.getElementById('rocketMult');
        const emojiEl = document.getElementById('rocketEmoji');
        const meterEl = document.getElementById('rocketMeter');
        const shipEl = document.getElementById('rocketShip');
        let mult = 1.0;
        let stopped = false;

        const resetRocket = () => {
          btn.textContent = 'Запустить ракету';
          btn.disabled = false;
          stopped = true;
          emojiEl.classList.remove('explode');
          emojiEl.style.bottom = '40px';
          multEl.textContent = 'x1.00';
          meterEl.style.width = '0%';
          shipEl.style.left = '0%';
        };

        const handleCrash = async () => {
          try {
            const res = await API.action('rocket', 'crash', { round_id: 0 });
            App.updateBalance(res.balance);
            Win.show({ name: 'Ракета взорвалась', emoji: '💥', value: res.profit });
          } catch (e) { /* server already knows the outcome */ }
          resetRocket();
        };

        const tick = () => {
          if (stopped) return;
          mult += 0.01 + Math.random() * 0.06;
          const shown = Math.min(mult, 1000);
          multEl.textContent = 'x' + shown.toFixed(2);
          btn.textContent = 'Забрать (x' + shown.toFixed(2) + ')';
          emojiEl.style.bottom = Math.min(150, (shown - 1) * 11) + 'px';
          meterEl.style.width = Math.min(100, ((shown - 1) / 9.9) * 100) + '%';
          shipEl.style.left = Math.min(100, ((shown - 1) / 9.9) * 100) + '%';

          const crashAt = 1.1 + Math.pow(Math.random(), 2.2) * 8;
          if (mult >= crashAt) {
            stopped = true;
            emojiEl.classList.add('explode');
            multEl.textContent = '💥';
            handleCrash();
            return;
          }
          requestAnimationFrame(tick);
        };
        requestAnimationFrame(tick);

        btn.onclick = async () => {
          if (stopped) return;
          stopped = true;
          btn.disabled = true;
          try {
            const res = await API.action('rocket', 'cashout', { round_id: 0, value: mult });
            if (res.crashed) {
              emojiEl.classList.add('explode');
              multEl.textContent = '💥';
              Win.show({ name: 'Не успел!', emoji: '💥', value: res.profit });
            } else {
              App.updateBalance(res.balance);
              Win.show({ name: `Забрал x${res.cashed_at}`, emoji: '🚀', value: res.profit });
            }
          } catch (err) {
            toast(err.message || 'Ошибка', 'error');
          }
          resetRocket();
        };
      } catch (err) {
        toast(err.message || 'Ошибка', 'error');
        btn.disabled = false;
      }
    };
  },

  /* ---------- МИНЫ ---------- */
  buildMines() {
    const stage = document.getElementById('gameStage');
    stage.innerHTML = `
      ${this._betBlock()}
      <label>Количество мин</label>
      <select id="minesCount">
        <option value="1">1 мина</option>
        <option value="3" selected>3 мины</option>
        <option value="5">5 мин</option>
        <option value="10">10 мин</option>
      </select>
      <div class="mines-grid" id="minesGrid"></div>
      <div class="multiplier-display" id="minesMult">x1.00</div>
      <div class="mines-controls">
        <button class="btn btn-green" id="minesCashout">Забрать</button>
        <button class="btn btn-primary" id="minesPlay">Начать игру</button>
      </div>
      <div class="modal-hint muted">Открывай плитки. Наступишь на мину — всё проиграно</div>
    `;

    const grid = document.getElementById('minesGrid');
    grid.innerHTML = '';
    for (let i = 0; i < 25; i++) {
      const t = document.createElement('div');
      t.className = 'mine-cell';
      t.dataset.tile = i;
      t.textContent = '⬜';
      grid.appendChild(t);
    }

    const playBtn = document.getElementById('minesPlay');
    const cashBtn = document.getElementById('minesCashout');

    playBtn.onclick = async () => {
      const bet = this.betValue();
      const mines = Number(document.getElementById('minesCount').value);
      playBtn.disabled = true;
      try {
        await API.startGame('mines', { bet, mines });
        grid.querySelectorAll('.mine-tile').forEach(t => {
          t.onclick = async () => {
            if (!t.classList.contains('opened')) {
              try {
                const res = await API.action('mines', 'open', { round_id: 0, tile: Number(t.dataset.tile) });
                t.classList.add('opened');
                App.updateBalance(res.balance);
                if (res.hit_mine) {
                  t.classList.add('mine');
                  t.textContent = '💣';
                  (res.mines || []).forEach(m => {
                    const el = grid.querySelector(`[data-tile="${m}"]`);
                    if (el) { el.classList.add('mine'); el.textContent = '💣'; }
                  });
                  Win.show({ name: 'Мина!', emoji: '💥', value: res.profit });
                  cashBtn.disabled = true;
                } else {
                  t.innerHTML = `<img src="${esc(PRIZE_IMG.normal)}" alt="">`;
                  document.getElementById('minesMult').textContent = 'x' + res.multiplier.toFixed(2);
                  cashBtn.disabled = false;
                  if (res.won_all) {
                    Win.show({ name: 'Все мины обойдены!', emoji: '🏆', image: PRIZE_IMG.shard, value: res.profit });
                    cashBtn.disabled = true;
                  }
                }
              } catch (err) { toast(err.message || 'Ошибка', 'error'); }
            }
          };
        });
      } catch (err) {
        toast(err.message || 'Ошибка', 'error');
        playBtn.disabled = false;
      }
    };

    cashBtn.onclick = async () => {
      try {
        const res = await API.action('mines', 'cashout', { round_id: 0 });
        App.updateBalance(res.balance);
        Win.show({ name: `Забрал x${res.multiplier}`, emoji: '💰', value: res.profit });
        cashBtn.disabled = true;
        grid.querySelectorAll('.mine-cell').forEach(t => t.classList.add('opened'));
      } catch (err) { toast(err.message || 'Ошибка', 'error'); }
    };
  },

  /* ---------- АПГРЕЙДЕР ---------- */
  buildUpgrader() {
    const stage = document.getElementById('gameStage');
    stage.innerHTML = `
      ${this._betBlock()}
      <div class="upgrader-target">
        <div class="upgrader-mult" id="upMult">x2.0</div>
        <div class="upgrader-chance" id="upChance">Шанс: 48%</div>
      </div>
      <label>Целевой множитель</label>
      <input type="number" id="upTarget" value="2" min="1.2" max="50" step="0.1" inputmode="decimal">
      <div class="quick-bets">
        <button class="btn btn-secondary" data-target="1.5">1.5</button>
        <button class="btn btn-secondary" data-target="2">2</button>
        <button class="btn btn-secondary" data-target="3">3</button>
        <button class="btn btn-secondary" data-target="5">5</button>
        <button class="btn btn-secondary" data-target="10">10</button>
        <button class="btn btn-secondary" data-target="25">25</button>
      </div>
      <div class="upg-slots">
        <div class="upg-slot">💎</div>
        <div class="upg-slot">💎</div>
        <div class="upg-slot">💎</div>
      </div>
      <button class="btn btn-primary btn-lg" id="upPlay">Апгрейдить</button>
      <div class="modal-hint muted">Чем выше множитель — тем меньше шанс выиграть</div>
    `;

    const targetEl = document.getElementById('upTarget');
    const multEl = document.getElementById('upMult');
    const chanceEl = document.getElementById('upChance');

    const upd = () => {
      const t = Math.max(1.2, Math.min(50, Number(targetEl.value) || 2));
      multEl.textContent = 'x' + t.toFixed(1);
      chanceEl.textContent = 'Шанс: ' + ((1 / t) * 0.96 * 100).toFixed(1) + '%';
    };
    targetEl.oninput = upd;
    upd();

    stage.querySelectorAll('[data-target]').forEach(b => {
      b.onclick = () => { targetEl.value = b.dataset.target; upd(); };
    });

    document.getElementById('upPlay').onclick = async () => {
      const btn = document.getElementById('upPlay');
      const bet = this.betValue();
      const target = Number(targetEl.value) || 2;
      btn.disabled = true;
      btn.textContent = 'Апгрейдим…';

      const slots = [...document.querySelectorAll('.upg-slot')];
      slots.forEach(s => s.classList.add('active'));
      await new Promise(r => setTimeout(r, 800));

      try {
        const res = await API.startGame('upgrader', { bet, target });
        slots.forEach(s => s.classList.remove('active'));
        slots[res.won ? 2 : 0].innerHTML =
          `<img src="${esc(res.won ? PRIZE_IMG.ring : PRIZE_IMG.normal)}" alt="">`;
        App.updateBalance(res.balance);
        Win.show({
          name: res.won ? `Апгрейд до x${res.multiplier}` : 'Не повезло',
          emoji: res.won ? '🎉' : '🗑',
          image: res.won ? PRIZE_IMG.ring : null,
          value: res.profit,
        });
      } catch (err) {
        slots.forEach(s => s.classList.remove('active'));
        toast(err.message || 'Ошибка', 'error');
      }
      btn.disabled = false;
      btn.textContent = 'Апгрейдить';
    };
  },
};
