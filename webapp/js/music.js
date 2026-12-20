/* ================= Background music player =================
 *
 * A small player in the corner: it plays the background tracks, lets the
 * player switch between them and turn the music off completely.
 *
 * Browsers block audio until the user interacts with the page, so playback
 * starts on the first tap anywhere.
 */
const Music = {
  tracks: [],
  index: 0,
  enabled: true,
  audio: null,
  ready: false,
  started: false,

  async init() {
    this.audio = new Audio();
    this.audio.loop = true;
    this.audio.volume = 0.35;
    this.audio.preload = 'none';

    // The choice is remembered between visits.
    try {
      const saved = localStorage.getItem('music_state');
      if (saved) {
        const st = JSON.parse(saved);
        if (typeof st.enabled === 'boolean') this.enabled = st.enabled;
        if (typeof st.index === 'number') this.index = st.index;
      }
    } catch (e) { /* storage may be blocked */ }

    try {
      const res = await fetch('/webapp/audio/manifest.json', { cache: 'no-cache' });
      if (!res.ok) throw new Error('no manifest');
      this.tracks = await res.json();
    } catch (e) {
      this.tracks = [];
    }

    this.render();
    this.bind();

    // The browser only allows audio after a user gesture.
    const kick = () => {
      if (!this.started && this.enabled && this.tracks.length) {
        this.started = true;
        this.play();
      }
      document.removeEventListener('pointerdown', kick);
      document.removeEventListener('keydown', kick);
    };
    document.addEventListener('pointerdown', kick);
    document.addEventListener('keydown', kick);
  },

  bind() {
    const toggle = document.getElementById('musicToggle');
    if (toggle) toggle.onclick = () => this.toggle();
    const next = document.getElementById('musicNext');
    if (next) next.onclick = () => this.next();
    const prev = document.getElementById('musicPrev');
    if (prev) prev.onclick = () => this.prev();
    const pick = document.getElementById('musicPick');
    if (pick) pick.onchange = () => this.select(Number(pick.value));
  },

  save() {
    try {
      localStorage.setItem('music_state', JSON.stringify({
        enabled: this.enabled, index: this.index,
      }));
    } catch (e) { /* ignore */ }
  },

  render() {
    const box = document.getElementById('musicBar');
    if (!box) return;
    if (!this.tracks.length) {
      box.classList.add('hidden');
      return;
    }
    box.classList.remove('hidden');

    const pick = document.getElementById('musicPick');
    if (pick) {
      pick.innerHTML = this.tracks
        .map((t, i) => `<option value="${i}">${esc(t.title)}</option>`)
        .join('');
      pick.value = String(this.index);
    }

    const toggle = document.getElementById('musicToggle');
    if (toggle) {
      toggle.textContent = this.enabled ? '🔊' : '🔇';
      toggle.title = this.enabled ? 'Выключить музыку' : 'Включить музыку';
      toggle.classList.toggle('off', !this.enabled);
    }

    const name = document.getElementById('musicName');
    if (name) {
      name.textContent = this.enabled ? this.tracks[this.index].title : 'Музыка выключена';
    }
  },

  play() {
    if (!this.audio || !this.tracks.length) return;
    this.audio.src = this.tracks[this.index].file;
    this.audio.volume = 0.35;
    const p = this.audio.play();
    if (p && p.catch) p.catch(() => { /* still blocked, will retry on a gesture */ });
  },

  stop() {
    if (!this.audio) return;
    this.audio.pause();
  },

  toggle() {
    this.enabled = !this.enabled;
    this.save();
    if (this.enabled) {
      this.started = true;
      this.play();
    } else {
      this.stop();
    }
    this.render();
  },

  select(i) {
    if (i < 0 || i >= this.tracks.length) return;
    this.index = i;
    this.save();
    if (this.enabled) {
      this.started = true;
      this.play();
    }
    this.render();
  },

  next() {
    this.select((this.index + 1) % this.tracks.length);
  },

  prev() {
    this.select((this.index - 1 + this.tracks.length) % this.tracks.length);
  },
};

window.addEventListener('DOMContentLoaded', () => {
  Music.init();
});
