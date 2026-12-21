/* ================= Games module ================= */
const GAME_IMG = {
  shells: '/webapp/img/game-shells.png',
  crane: '/webapp/img/game-crane.png',
  roulette: '/webapp/img/game-roulette.png',
  rocket: '/webapp/img/game-rocket.png',
  mines: '/webapp/img/game-mines.png',
  upgrader: '/webapp/img/game-upgrader.png',
  plinko: '/webapp/img/game-plinko.png',
  darts: '/webapp/img/game-darts.png',
  wheel: '/webapp/img/game-wheel.png',
  rps: '/webapp/img/game-rps.png',
};

// The cheap drops (coins, bears, hearts, diamonds) are gone from the cases,
// so they are gone from the art list as well.
const PRIZE_IMG = {
  normal: '/webapp/img/bear.png',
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
      plinko: () => this.buildPlinko(),
      darts: () => this.buildDarts(),
      wheel: () => this.buildWheel(),
      rps: () => this.buildRps(),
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
        <div class="shell" data-shell="0"><img src="/webapp/img/shell-0.png" alt="Стакан"></div>
        <div class="shell" data-shell="1"><img src="/webapp/img/shell-1.png" alt="Стакан"></div>
        <div class="shell" data-shell="2"><img src="/webapp/img/shell-2.png" alt="Стакан"></div>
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
        shells[reveal.ball].innerHTML = '<img class="ball" src="/webapp/img/ball.png" alt="">';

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
    // The prizes stay hidden behind question marks — nobody gets to see
    // what is in the box before the claw lands.
    const prizes = document.getElementById('cranePrizes');
    const SLOTS = 7;
    for (let i = 0; i < SLOTS; i++) {
      const d = document.createElement('div');
      d.className = 'crane-prize';
      d.innerHTML = '<span class="crane-q">?</span>';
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
            // Light up the prize the claw landed on.
            const imgs = [...document.querySelectorAll('.crane-prize')];
            if (imgs.length) {
              const idx = Math.min(imgs.length - 1,
                Math.max(0, Math.round(((stopX - 10) / 80) * (imgs.length - 1))));
              imgs[idx].classList.add('grabbed');
            }
            App.updateBalance(res.balance);
            Win.show({
              name: `Кран x${res.multiplier}`,
              emoji: res.multiplier >= 1 ? '🎉' : '😔',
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
      <div class="rocket-stage" id="rocketStage">
        <div class="rocket-sky" id="rocketSky"></div>
        <div class="rocket-hill"></div>
        <div class="rocket-path"></div>
        <div class="rocket-trail" id="rocketTrail"></div>
        <div class="rocket-ship" id="rocketShip">
          <div class="rocket-flame"></div>
          <svg viewBox="0 0 60 110" class="rocket-svg" aria-hidden="true">
            <defs>
              <linearGradient id="rkBody" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0%" stop-color="#e2e8f0"/>
                <stop offset="45%" stop-color="#ffffff"/>
                <stop offset="100%" stop-color="#94a3b8"/>
              </linearGradient>
            </defs>
            <path d="M30 4 C44 20 44 66 30 88 C16 66 16 20 30 4 Z" fill="url(#rkBody)"/>
            <circle cx="30" cy="34" r="9" fill="#38bdf8" stroke="#0ea5e9" stroke-width="3"/>
            <circle cx="30" cy="34" r="4.5" fill="#bae6fd"/>
            <path d="M12 60 L4 84 L20 74 Z" fill="#ef4444"/>
            <path d="M48 60 L56 84 L40 74 Z" fill="#ef4444"/>
            <rect x="22" y="78" width="16" height="8" rx="3" fill="#64748b"/>
          </svg>
        </div>
        <div class="rocket-mult" id="rocketMult">x1.00</div>
        <div class="rocket-hud">
          <span class="rocket-hud-label">Ставка</span>
          <span class="rocket-hud-value" id="rocketBet">—</span>
        </div>
        <div class="rocket-meter-wrap">
          <div class="rocket-meter" id="rocketMeter" style="width:0%"></div>
          <div class="rocket-ticks" id="rocketTicks"></div>
        </div>
        <div class="rocket-explosion" id="rocketBoom"></div>
      </div>
      <button class="btn btn-green btn-lg" id="rocketPlay">Запустить ракету</button>
      <div class="modal-hint muted">Забери выигрыш до взрыва</div>
    `;

    // A field of stars, generated once per build.
    const sky = document.getElementById('rocketSky');
    let stars = '';
    for (let i = 0; i < 70; i++) {
      const x = (Math.random() * 100).toFixed(2);
      const y = (Math.random() * 100).toFixed(2);
      const s = (Math.random() * 1.8 + 0.6).toFixed(2);
      const o = (Math.random() * 0.6 + 0.25).toFixed(2);
      const d = (Math.random() * 3).toFixed(1);
      stars += `<i class="rocket-star" style="left:${x}%;top:${y}%;width:${s}px;height:${s}px;opacity:${o};animation-delay:${d}s"></i>`;
    }
    sky.innerHTML = stars;

    // Multiplier ticks under the bar.
    const ticks = document.getElementById('rocketTicks');
    ticks.innerHTML = [2, 3, 5, 10, 20, 50, 100]
      .map((m) => `<span class="rocket-tick" data-mult="${m}">x${m}</span>`)
      .join('');

    document.getElementById('rocketPlay').onclick = async () => {
      const btn = document.getElementById('rocketPlay');
      const bet = this.betValue();
      btn.disabled = true;
      document.getElementById('rocketBet').textContent = fmt(bet) + ' TON';
      try {
        await API.startGame('rocket', { bet });
        btn.textContent = 'Забрать (x1.00)';
        btn.classList.add('rocket-cashing');

        const multEl = document.getElementById('rocketMult');
        const shipEl = document.getElementById('rocketShip');
        const meterEl = document.getElementById('rocketMeter');
        const trailEl = document.getElementById('rocketTrail');
        const boomEl = document.getElementById('rocketBoom');
        const stageEl = document.getElementById('rocketStage');
        let mult = 1.0;
        let stopped = false;

        const resetRocket = () => {
          btn.textContent = 'Запустить ракету';
          btn.disabled = false;
          btn.classList.remove('rocket-cashing');
          stopped = true;
          shipEl.classList.remove('crashed', 'flying');
          stageEl.classList.remove('launched');
          multEl.textContent = 'x1.00';
          multEl.classList.remove('boom');
          meterEl.style.width = '0%';
          trailEl.innerHTML = '';
          boomEl.innerHTML = '';
          boomEl.classList.remove('active');
        };

        const handleCrash = async () => {
          try {
            const res = await API.action('rocket', 'crash', { round_id: 0 });
            App.updateBalance(res.balance);
            Win.show({ name: 'Ракета взорвалась', emoji: '💥', value: res.profit });
          } catch (e) { /* the server already knows the outcome */ }
          resetRocket();
        };

        const explode = () => {
          shipEl.classList.add('crashed');
          multEl.classList.add('boom');
          multEl.textContent = '💥';
          boomEl.classList.add('active');
          // Put the explosion where the rocket actually is.
          boomEl.style.left = shipEl.style.left || '12%';
          boomEl.style.bottom = shipEl.style.bottom || '26%';
          const bits = [];
          for (let i = 0; i < 26; i++) {
            const a = (Math.PI * 2 * i) / 26 + Math.random() * 0.3;
            const d = 40 + Math.random() * 90;
            bits.push(
              `<i class="rocket-bit" style="--dx:${(Math.cos(a) * d).toFixed(0)}px;--dy:${(Math.sin(a) * d).toFixed(0)}px;--s:${(Math.random() * 7 + 3).toFixed(0)}px;animation-delay:${(Math.random() * 0.12).toFixed(2)}s"></i>`
            );
          }
          boomEl.innerHTML = bits.join('');
        };

        const tick = () => {
          if (stopped) return;
          mult += 0.01 + Math.random() * 0.06;
          const shown = Math.min(mult, 1000);
          multEl.textContent = 'x' + shown.toFixed(2);
          btn.textContent = 'Забрать (x' + shown.toFixed(2) + ')';

          // The rocket flies across the stage, from the bottom-left corner to
          // the top-right one.  The curve slows down as the multiplier grows.
          const progress = Math.min(1, (shown - 1) / 9.9);
          const eased = 1 - Math.pow(1 - progress, 1.55);
          const left = 8 + eased * 78;
          const bottom = 6 + eased * 62;
          shipEl.style.left = left.toFixed(2) + '%';
          shipEl.style.bottom = bottom.toFixed(2) + '%';
          // It tilts into the direction of the flight.
          const tilt = 28 + eased * 14;
          shipEl.style.transform =
            `rotate(${tilt.toFixed(1)}deg) scale(${(1 + eased * 0.22).toFixed(2)})`;
          meterEl.style.width = (progress * 100).toFixed(1) + '%';

          // Exhaust trail.
          trailEl.insertAdjacentHTML(
            'afterbegin',
            `<i class="rocket-puff" style="--x:${left.toFixed(2)}%;--y:${bottom.toFixed(2)}%"></i>`
          );
          if (trailEl.children.length > 18) trailEl.lastChild.remove();

          const crashAt = 1.1 + Math.pow(Math.random(), 2.2) * 8;
          if (mult >= crashAt) {
            stopped = true;
            explode();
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
              explode();
              Win.show({ name: 'Не успел!', emoji: '💥', value: res.profit });
            } else {
              shipEl.classList.remove('flying');
              stageEl.classList.add('landed');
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
        <div class="upgrader-chance" id="upChance">Ставка на выбранный множитель</div>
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
      <div class="upg-ladder" id="upLadder">
        <div class="upg-step" data-step="1"><span class="upg-step-mult">x1.5</span><span class="upg-step-bar"></span></div>
        <div class="upg-step" data-step="2"><span class="upg-step-mult">x3</span><span class="upg-step-bar"></span></div>
        <div class="upg-step" data-step="3"><span class="upg-step-mult">x10</span><span class="upg-step-bar"></span></div>
      </div>
      <button class="btn btn-primary btn-lg" id="upPlay">Апгрейдить</button>
      <div class="modal-hint muted">Чем выше множитель — тем меньше шанс выиграть</div>
    `;

    const targetEl = document.getElementById('upTarget');
    const multEl = document.getElementById('upMult');
    const chanceEl = document.getElementById('upChance');
    const ladder = document.getElementById('upLadder');

    const upd = () => {
      const t = Math.max(1.2, Math.min(50, Number(targetEl.value) || 2));
      multEl.textContent = 'x' + t.toFixed(1);
      chanceEl.textContent = 'Ставка на выбранный множитель';
      // Light up the ladder steps the target passes.
      ladder.querySelectorAll('.upg-step').forEach((s) => {
        const need = Number(s.dataset.step === '1' ? 1.5 : s.dataset.step === '2' ? 3 : 10);
        s.classList.toggle('reached', t >= need);
        s.classList.toggle('target', Math.abs(t - need) < 0.05);
      });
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

      const steps = [...document.querySelectorAll('.upg-step')];
      steps.forEach(s => s.classList.add('active'));
      await new Promise(r => setTimeout(r, 800));

      try {
        const res = await API.startGame('upgrader', { bet, target });
        steps.forEach(s => s.classList.remove('active'));
        const winStep = res.won ? steps[steps.length - 1] : steps[0];
        winStep.classList.add(res.won ? 'won' : 'lost');
        winStep.innerHTML = res.won
          ? `<span class="upg-step-mult">x${res.multiplier}</span><span class="upg-step-bar"></span>`
          : `<span class="upg-step-mult">✖</span><span class="upg-step-bar"></span>`;
        App.updateBalance(res.balance);
        Win.show({
          name: res.won ? `Апгрейд до x${res.multiplier}` : 'Не повезло',
          emoji: res.won ? '🎉' : '🗑',
          value: res.profit,
        });
      } catch (err) {
        steps.forEach(s => s.classList.remove('active'));
        toast(err.message || 'Ошибка', 'error');
      }
      btn.disabled = false;
      btn.textContent = 'Апгрейдить';
    };
  },

  /* ---------- ПЛИНК ---------- */
  buildPlinko() {
    const stage = document.getElementById('gameStage');
    const ROWS = 10;
    stage.innerHTML = `
      ${this._betBlock()}
      <div class="plinko-board" id="plinkoBoard">
        <div class="plinko-pegs" id="plinkoPegs"></div>
        <img class="plinko-ball" id="plinkoBall" src="/webapp/img/plinko-ball.png" alt="">
        <div class="plinko-slots" id="plinkoSlots"></div>
      </div>
      <button class="btn btn-green btn-lg" id="plinkoPlay">Бросить шарик</button>
      <div class="modal-hint muted">Шарик падает по гвоздям — чем ниже ячейка, тем больше выигрыш</div>
    `;

    // The pegs: a triangle of nails.
    const pegs = document.getElementById('plinkoPegs');
    let html = '';
    for (let r = 0; r < ROWS; r++) {
      const count = r + 2;
      for (let c = 0; c < count; c++) {
        const left = ((c + 1) / (count + 1)) * 100;
        html += `<img class="plinko-peg" src="/webapp/img/plinko-peg.png" alt="" style="left:${left.toFixed(2)}%;top:${(r * 8.6 + 6).toFixed(2)}%">`;
      }
    }
    pegs.innerHTML = html;

    // The slots at the bottom.
    const slots = document.getElementById('plinkoSlots');
    slots.innerHTML = Array.from({ length: ROWS + 1 }, (_, i) =>
      `<div class="plinko-slot" data-slot="${i}"><span>x?</span></div>`
    ).join('');

    document.getElementById('plinkoPlay').onclick = async () => {
      const btn = document.getElementById('plinkoPlay');
      const bet = this.betValue();
      btn.disabled = true;
      btn.textContent = 'Падает...';
      try {
        const res = await API.startGame('plinko', { bet, rows: ROWS });
        await this._playPlinko(res);
        App.updateBalance(res.balance);
        Win.show({
          name: res.won ? `Ячейка x${res.raw_multiplier}` : 'Промах',
          emoji: res.won ? '🎯' : '💀',
          value: res.profit,
        });
      } catch (err) {
        toast(err.message || 'Ошибка', 'error');
      }
      btn.disabled = false;
      btn.textContent = 'Бросить шарик';
    };
  },

  async _playPlinko(res) {
    const ball = document.getElementById('plinkoBall');
    const board = document.getElementById('plinkoBoard');
    const path = res.path || [];
    const rows = res.rows || 10;
    const slots = [...document.querySelectorAll('.plinko-slot')];
    slots.forEach((s) => s.classList.remove('landed', 'win'));

    // Start above the first peg.
    ball.style.left = '50%';
    ball.style.top = '2%';
    board.classList.add('dropping');

    // Follow the server's path, row by row.  The ball drops slowly so the
    // player can actually follow where it goes.
    for (let r = 0; r < path.length; r++) {
      const left = path[r] === 1 ? 50 + ((r + 2) / (rows + 2)) * 100 : 50 - ((r + 2) / (rows + 2)) * 100;
      ball.style.left = left.toFixed(2) + '%';
      ball.style.top = (r * 8.6 + 12).toFixed(2) + '%';
      await new Promise((r2) => setTimeout(r2, 260));
    }

    // Land in the slot.
    const target = slots[res.slot];
    if (target) {
      target.classList.add('landed');
      if (res.won) target.classList.add('win');
      target.querySelector('span').textContent = 'x' + res.raw_multiplier;
      ball.style.left = target.style.left || '50%';
    }
    ball.style.top = '86%';
    await new Promise((r2) => setTimeout(r2, 700));
    board.classList.remove('dropping');
  },

  /* ---------- ДАРТС ---------- */
  buildDarts() {
    const stage = document.getElementById('gameStage');
    stage.innerHTML = `
      ${this._betBlock()}
      <div class="darts-board" id="dartsBoard">
        <svg viewBox="-110 -110 220 220" class="darts-svg">
          <circle cx="0" cy="0" r="100" fill="#111827" stroke="#334155" stroke-width="2"/>
          <circle cx="0" cy="0" r="42" fill="#1e293b" stroke="#334155" stroke-width="1.5"/>
          <circle cx="0" cy="0" r="20" fill="#b91c1c" stroke="#fca5a5" stroke-width="1.5"/>
          <circle cx="0" cy="0" r="6" fill="#fbbf24"/>
          <circle cx="0" cy="0" r="100" fill="none" stroke="#475569" stroke-width="4"
                  stroke-dasharray="10 8"/>
          <circle cx="0" cy="0" r="62" fill="none" stroke="#475569" stroke-width="2.5"
                  stroke-dasharray="6 6"/>
          <circle cx="0" cy="0" r="88" fill="none" stroke="#64748b" stroke-width="2"
                  stroke-dasharray="5 7"/>
          <g stroke="#334155" stroke-width="1">
            <line x1="-100" y1="0" x2="100" y2="0"/>
            <line x1="0" y1="-100" x2="0" y2="100"/>
            <line x1="-71" y1="-71" x2="71" y2="71"/>
            <line x1="71" y1="-71" x2="-71" y2="71"/>
          </g>
        </svg>
        <img class="darts-dart" id="dartsDart" src="/webapp/img/dart.png" alt="">
        <div class="darts-ring-label" id="dartsLabel"></div>
      </div>
      <button class="btn btn-green btn-lg" id="dartsPlay">Бросить дротик</button>
      <div class="modal-hint muted">Чем ближе к бублику — тем крупнее выплата</div>
    `;

    const RING_NAMES = ['Бублик', 'Двойное яблочко', 'Тройное поле', 'Одиночное поле', 'Промах'];

    document.getElementById('dartsPlay').onclick = async () => {
      const btn = document.getElementById('dartsPlay');
      const bet = this.betValue();
      btn.disabled = true;
      btn.textContent = 'Бросаем...';
      try {
        const res = await API.startGame('darts', { bet });
        const dart = document.getElementById('dartsDart');
        const label = document.getElementById('dartsLabel');
        dart.classList.remove('hit');
        label.textContent = '';
        await new Promise((r2) => setTimeout(r2, 350));
        dart.style.left = (50 + (res.x / 110) * 50).toFixed(2) + '%';
        dart.style.top = (50 + (res.y / 110) * 50).toFixed(2) + '%';
        dart.classList.add('hit');
        label.textContent = RING_NAMES[res.ring] || '';
        label.className = 'darts-ring-label ' + (res.won ? 'win' : 'lose');
        await new Promise((r2) => setTimeout(r2, 500));
        App.updateBalance(res.balance);
        Win.show({
          name: res.won ? `${RING_NAMES[res.ring]} — x${res.raw_multiplier}` : 'Промах!',
          emoji: res.won ? '🎯' : '💀',
          value: res.profit,
        });
      } catch (err) {
        toast(err.message || 'Ошибка', 'error');
      }
      btn.disabled = false;
      btn.textContent = 'Бросить дротик';
    };
  },

  /* ---------- КОЛЕСО ---------- */
  buildWheel() {
    const stage = document.getElementById('gameStage');
    const SECTORS = [
      ['Пусто', 0.0, '🟤'], ['x1.2', 1.2, '🟢'], ['x1.5', 1.5, '🔵'], ['x2', 2.0, '🟡'],
      ['x3', 3.0, '🟠'], ['x5', 5.0, '🔴'], ['x10', 10.0, '🟣'], ['x25', 25.0, '💎'],
    ];
    const WEIGHTS = [55.0, 17.0, 12.0, 8.0, 4.5, 2.4, 0.9, 0.2];
    const total = WEIGHTS.reduce((a, b) => a + b, 0);

    // Build the wheel as SVG wedges, sized by their weight.
    let acc = 0;
    const wedges = SECTORS.map(([label, mult, emoji], i) => {
      const sweep = (WEIGHTS[i] / total) * 360;
      const start = acc;
      acc += sweep;
      const a0 = ((start - 90) * Math.PI) / 180;
      const a1 = ((start + sweep - 90) * Math.PI) / 180;
      const R = 100;
      const x0 = R * Math.cos(a0), y0 = R * Math.sin(a0);
      const x1 = R * Math.cos(a1), y1 = R * Math.sin(a1);
      const mid = ((start + sweep / 2 - 90) * Math.PI) / 180;
      const lx = 62 * Math.cos(mid), ly = 62 * Math.sin(mid);
      const color = ['#1f2937', '#065f46', '#1e40af', '#a16207', '#c2410c', '#b91c1c', '#6b21a8', '#0e7490'][i];
      return `<path d="M0 0 L${x0.toFixed(1)} ${y0.toFixed(1)} A${R} ${R} 0 ${sweep > 180 ? 1 : 0} 1 ${x1.toFixed(1)} ${y1.toFixed(1)} Z"
                    fill="${color}" stroke="#0f172a" stroke-width="1.5"/>
              <text x="${lx.toFixed(1)}" y="${ly.toFixed(1)}" fill="#e2e8f0" font-size="12"
                    font-weight="700" text-anchor="middle" dominant-baseline="middle">${label}</text>`;
    }).join('');

    stage.innerHTML = `
      ${this._betBlock()}
      <div class="wheel-wrap">
        <div class="wheel-pointer"></div>
        <svg viewBox="-110 -110 220 220" class="wheel-svg" id="wheelSvg">
          <circle cx="0" cy="0" r="104" fill="#0f172a" stroke="#334155" stroke-width="3"/>
          ${wedges}
          <image href="/webapp/img/wheel-hub.png" x="-32" y="-32" width="64" height="64"/>
        </svg>
        <div class="wheel-glow" id="wheelGlow"></div>
      </div>
      <button class="btn btn-green btn-lg" id="wheelPlay">Крутить колесо</button>
      <div class="modal-hint muted">Крути колесо — сектор решает, сколько заберёшь</div>
    `;

    document.getElementById('wheelPlay').onclick = async () => {
      const btn = document.getElementById('wheelPlay');
      const bet = this.betValue();
      btn.disabled = true;
      btn.textContent = 'Крутим...';
      try {
        const res = await API.startGame('wheel', { bet });
        const svg = document.getElementById('wheelSvg');
        const glow = document.getElementById('wheelGlow');
        // Turn to the winning sector: the pointer sits at the top.
        const sector = res.sector;
        let before = 0;
        for (let i = 0; i < sector; i++) before += (WEIGHTS[i] / total) * 360;
        const sweep = (WEIGHTS[sector] / total) * 360;
        const mid = before + sweep / 2;
        // A few extra turns so it looks like a real spin.
        const turns = 6 * 360;
        svg.style.transition = 'transform 3.4s cubic-bezier(.15,.85,.1,1)';
        svg.style.transform = `rotate(${turns + (360 - mid) + 360}deg)`;
        glow.classList.add('active');
        await new Promise((r2) => setTimeout(r2, 3500));
        App.updateBalance(res.balance);
        Win.show({
          name: res.won ? `${res.label}` : 'Пусто',
          emoji: res.emoji || '🎡',
          value: res.profit,
        });
        svg.style.transition = 'none';
        svg.style.transform = 'rotate(0deg)';
        glow.classList.remove('active');
      } catch (err) {
        toast(err.message || 'Ошибка', 'error');
      }
      btn.disabled = false;
      btn.textContent = 'Крутить колесо';
    };
  },

  /* ---------- КАМЕНЬ-НОЖНИЦЫ-БУМАГА ---------- */
  buildRps() {
    const stage = document.getElementById('gameStage');
    const CHOICES = [
      ['rock', '✊', 'Камень'],
      ['scissors', '✂️', 'Ножницы'],
      ['paper', '✋', 'Бумага'],
    ];
    stage.innerHTML = `
      ${this._betBlock()}
      <div class="rps-arena">
        <div class="rps-side">
          <div class="rps-label">Ты</div>
          <div class="rps-hand" id="rpsPlayer">❔</div>
        </div>
        <div class="rps-versus">VS</div>
        <div class="rps-side">
          <div class="rps-label">Казино</div>
          <div class="rps-hand" id="rpsBot">❔</div>
        </div>
      </div>
      <div class="rps-choices" id="rpsChoices">
        ${CHOICES.map(([id, emoji, name]) =>
          `<button class="btn btn-secondary rps-choice" data-choice="${id}">${emoji}<span>${name}</span></button>`
        ).join('')}
      </div>
      <div class="rps-result" id="rpsResult"></div>
    `;

    document.querySelectorAll('.rps-choice').forEach((b) => {
      b.onclick = async () => {
        const choice = b.dataset.choice;
        const bet = this.betValue();
        document.querySelectorAll('.rps-choice').forEach((x) => (x.disabled = true));
        try {
          const res = await API.startGame('rps', { bet, kind: choice });
          const player = document.getElementById('rpsPlayer');
          const bot = document.getElementById('rpsBot');
          const result = document.getElementById('rpsResult');

          player.classList.add('shake');
          bot.classList.add('shake');
          await new Promise((r2) => setTimeout(r2, 420));
          player.classList.remove('shake');
          bot.classList.remove('shake');

          player.textContent = res.choice_emoji;
          bot.textContent = res.opponent_emoji;
          result.className = 'rps-result ' + res.outcome;
          result.textContent =
            res.outcome === 'win' ? 'Ты победил! 🎉'
            : res.outcome === 'draw' ? 'Ничья 🤝'
            : 'Казино победило 😈';
          App.updateBalance(res.balance);
          Win.show({
            name: res.outcome === 'win' ? 'Победа!' : res.outcome === 'draw' ? 'Ничья' : 'Проигрыш',
            emoji: res.choice_emoji,
            value: res.profit,
          });
        } catch (err) {
          toast(err.message || 'Ошибка', 'error');
        } finally {
          document.querySelectorAll('.rps-choice').forEach((x) => (x.disabled = false));
        }
      };
    });
  },
};
