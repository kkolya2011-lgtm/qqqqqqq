/* ================= Subscription gate =================
 *
 * The player has to be in the channel and in the chat before they can play.
 * The "Я ПОДПИСАЛСЯ" button re-checks the state on the server.
 *
 * The old version of this screen had a bug: the first click did nothing
 * because the button was left in a loading state and the follow-up request
 * never went out.  Here the button is always re-enabled, every click starts a
 * fresh check, and a failed check never leaves the player stuck.
 */
const SubGate = {
  checking: false,
  attempts: 0,

  init() {
    const btn = document.getElementById('subCheck');
    if (btn) btn.onclick = () => this.check();
    // When the player comes back from Telegram the check runs again.
    document.addEventListener('visibilitychange', () => {
      if (!document.hidden && this.isOpen()) this.check();
    });
  },

  isOpen() {
    const block = document.getElementById('sub-block');
    return block && !block.classList.contains('hidden');
  },

  links(channel, chat) {
    const c = document.getElementById('subChannel');
    const h = document.getElementById('subChat');
    if (c) c.href = channel || '#';
    if (h) h.href = chat || '#';
  },

  show(channel, chat) {
    const block = document.getElementById('sub-block');
    if (!block) return;
    this.links(channel, chat);
    block.classList.remove('hidden');
    const app = document.getElementById('app');
    if (app) app.classList.add('hidden');
  },

  hide() {
    const block = document.getElementById('sub-block');
    if (block) block.classList.add('hidden');
    const app = document.getElementById('app');
    if (app) app.classList.remove('hidden');
  },

  hint(text, isError) {
    const el = document.getElementById('subHint');
    if (!el) return;
    el.textContent = text || '';
    el.classList.toggle('err', !!isError);
  },

  async check() {
    if (this.checking) return;
    this.checking = true;
    this.attempts++;

    const btn = document.getElementById('subCheck');
    if (btn) {
      btn.classList.add('loading');
      btn.textContent = 'Проверяем…';
    }
    this.hint('');

    try {
      const res = await API.subscription();
      if (res && res.subscribed) {
        this.hide();
        this.hint('');
        if (tg && tg.HapticFeedback) tg.HapticFeedback.notificationOccurred('success');
        return;
      }
      const missing = (res && res.missing) || [];
      const where = missing.length
        ? 'Подпишись: ' + missing.map((m) => '@' + m).join(', ')
        : 'Подписка не найдена. Подпишись и попробуй ещё раз.';
      this.hint(where, true);
      if (tg && tg.HapticFeedback) tg.HapticFeedback.notificationOccurred('error');
    } catch (err) {
      this.hint(err.message || 'Не удалось проверить подписку', true);
    } finally {
      // The button always comes back, so the next click always works.
      if (btn) {
        btn.classList.remove('loading');
        btn.textContent = 'Я ПОДПИСАЛСЯ';
      }
      this.checking = false;
    }
  },
};

window.addEventListener('DOMContentLoaded', () => {
  SubGate.init();
});
