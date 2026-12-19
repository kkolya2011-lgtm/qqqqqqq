// Minimal CDP client (no npm deps): drives the Yandex browser over the
// DevTools Protocol to complete the GitHub device-code authorization.
const http = require('http');
const crypto = require('crypto');
const net = require('net');

const HOST = '127.0.0.1';
const PORT = 9222;

function httpGet(path) {
  return new Promise((resolve, reject) => {
    const req = http.get({ host: HOST, port: PORT, path }, (res) => {
      let data = '';
      res.on('data', (c) => (data += c));
      res.on('end', () => resolve(JSON.parse(data)));
    });
    req.on('error', reject);
    req.setTimeout(10000, () => req.destroy(new Error('timeout')));
  });
}

// Tiny websocket client (RFC 6455) good enough for CDP.
class WS {
  constructor(url) {
    const u = new URL(url);
    this.sock = net.connect(Number(u.port), u.hostname);
    this.buf = Buffer.alloc(0);
    this.handlers = new Map();
    this.nextId = 1;
    this.ready = new Promise((resolve, reject) => {
      this.sock.on('error', reject);
      this.sock.on('connect', () => {
        const key = crypto.randomBytes(16).toString('base64');
        this.sock.write(
          `GET ${u.pathname}${u.search} HTTP/1.1\r\n` +
          `Host: ${u.host}\r\n` +
          'Upgrade: websocket\r\n' +
          'Connection: Upgrade\r\n' +
          `Sec-WebSocket-Key: ${key}\r\n` +
          'Sec-WebSocket-Version: 13\r\n\r\n'
        );
        const onData = (chunk) => {
          this.buf = Buffer.concat([this.buf, chunk]);
          const idx = this.buf.indexOf('\r\n\r\n');
          if (idx === -1) return;
          this.buf = this.buf.slice(idx + 4);
          this.sock.removeListener('data', onData);
          this.sock.on('data', (d) => this._onData(d));
          resolve();
        };
        this.sock.on('data', onData);
      });
    });
  }

  _onData(chunk) {
    this.buf = Buffer.concat([this.buf, chunk]);
    while (this.buf.length >= 2) {
      const len0 = this.buf[1] & 127;
      let offset = 2;
      let len = len0;
      if (len0 === 126) {
        if (this.buf.length < 4) return;
        len = this.buf.readUInt16BE(2);
        offset = 4;
      } else if (len0 === 127) {
        if (this.buf.length < 10) return;
        len = Number(this.buf.readBigUInt64BE(2));
        offset = 10;
      }
      if (this.buf.length < offset + len) return;
      const payload = this.buf.slice(offset, offset + len).toString();
      this.buf = this.buf.slice(offset + len);
      try {
        const msg = JSON.parse(payload);
        if (msg.id && this.handlers.has(msg.id)) {
          const { resolve, reject } = this.handlers.get(msg.id);
          this.handlers.delete(msg.id);
          msg.error ? reject(new Error(JSON.stringify(msg.error))) : resolve(msg.result);
        }
      } catch (_) {}
    }
  }

  send(method, params = {}) {
    const id = this.nextId++;
    const payload = JSON.stringify({ id, method, params });
    const len = Buffer.byteLength(payload);
    let header;
    if (len < 126) {
      header = Buffer.from([0x81, len]);
    } else if (len < 65536) {
      header = Buffer.alloc(4);
      header[0] = 0x81; header[1] = 126;
      header.writeUInt16BE(len, 2);
    } else {
      header = Buffer.alloc(10);
      header[0] = 0x81; header[1] = 127;
      header.writeBigUInt64BE(BigInt(len), 2);
    }
    this.sock.write(Buffer.concat([header, Buffer.from(payload)]));
    return new Promise((resolve, reject) => {
      this.handlers.set(id, { resolve, reject });
      setTimeout(() => {
        if (this.handlers.has(id)) {
          this.handlers.delete(id);
          reject(new Error('timeout ' + method));
        }
      }, 30000);
    });
  }

  async eval(expression) {
    const r = await this.send('Runtime.evaluate', {
      expression,
      awaitPromise: true,
      returnByValue: true,
    });
    if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails));
    return r.result.value;
  }

  close() { try { this.sock.destroy(); } catch (_) {} }
}

async function main() {
  const code = process.argv[2];
  if (!code) throw new Error('usage: node tests/cdp_github_auth.js <device-code>');

  const targets = await httpGet('/json/list');
  let page = targets.find((t) => t.type === 'page' && t.url.includes('github.com'));
  if (!page) {
    const r = await httpGet('/json/new?about:blank');
    page = r;
  }

  const ws = new WS(page.webSocketDebuggerUrl);
  await ws.ready;
  await ws.send('Runtime.enable');
  await ws.send('Page.enable');

  // Go to the device page if we are not already there.
  await ws.eval(`location.href='https://github.com/login/device'`);
  await new Promise((r) => setTimeout(r, 4000));

  const loggedIn = await ws.eval(
    `!!(document.querySelector('meta[name="user-login"]') || (document.cookie && document.cookie.includes('logged_in')))`
  );
  console.log('github page ready, loggedIn=', loggedIn);
  console.log('title=', await ws.eval('document.title'));

  // Fill in the code.
  const filled = await ws.eval(`(() => {
    const input = document.querySelector('input[name="user_code"], #user_code, input[autocomplete="one-time-code"]');
    if (!input) return 'no-input';
    const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
    setter.call(input, ${JSON.stringify(code)});
    input.dispatchEvent(new Event('input', { bubbles: true }));
    input.dispatchEvent(new Event('change', { bubbles: true }));
    const form = input.closest('form');
    if (form) form.submit();
    return 'submitted';
  })()`);
  console.log('code submit:', filled);

  await new Promise((r) => setTimeout(r, 5000));
  console.log('after submit url=', await ws.eval('location.href'));
  console.log('body text snippet=', (await ws.eval('document.body.innerText')).slice(0, 400));

  ws.close();
}

main().catch((e) => { console.error('ERR', e.message); process.exit(1); });
