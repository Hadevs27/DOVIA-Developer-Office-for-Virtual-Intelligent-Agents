// DOVIA WebSocket client: reconnect with backoff, event dedupe, REST resync on reconnect.
export class EventSocket {
  constructor(path = '/ws/events') {
    this.path = path;
    this.listeners = new Set();
    this.seen = new Set();
    this.ws = null;
    this.closedByUser = false;
    this.retry = 0;
    this.retryTimer = null;
    this.resyncHandlers = new Set();
    this.connected = false;
  }

  onEvent(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); }
  onResync(fn) { this.resyncHandlers.add(fn); return () => this.resyncHandlers.delete(fn); }

  connect() {
    this.closedByUser = false;
    if (this.retryTimer) { clearTimeout(this.retryTimer); this.retryTimer = null; }
    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
    this.ws = new WebSocket(`${proto}//${location.host}${this.path}`);
    this.ws.onopen = () => {
      const wasReconnect = this.retry > 0;
      this.retry = 0;
      this.connected = true;
      this.emitLocal({ type: 'client.connected' });
      if (wasReconnect) this.resyncHandlers.forEach((fn) => { try { fn(); } catch {} });
    };
    this.ws.onmessage = (msg) => {
      let data;
      try { data = JSON.parse(msg.data); } catch { return; }
      if (data.type === 'heartbeat' || data.type === 'ws.connected') return;
      const id = data.event_id || `${data.type}:${data.timestamp}`;
      if (this.seen.has(id)) return; // never duplicate activities
      this.seen.add(id);
      if (this.seen.size > 2000) { const arr = [...this.seen].slice(-1000); this.seen = new Set(arr); }
      this.listeners.forEach((fn) => { try { fn(data); } catch (err) { console.error(err); } });
    };
    this.ws.onclose = () => {
      this.connected = false;
      if (this.closedByUser) return;
      this.retry += 1;
      const delay = Math.min(1000 * 2 ** Math.min(this.retry, 5), 15000);
      this.retryTimer = setTimeout(() => { this.retryTimer = null; this.connect(); }, delay);
    };
    this.ws.onerror = () => { try { this.ws.close(); } catch {} };
  }

  emitLocal(ev) { this.listeners.forEach((fn) => { try { fn(ev); } catch {} }); }
  close() {
    this.closedByUser = true;
    if (this.retryTimer) { clearTimeout(this.retryTimer); this.retryTimer = null; }
    if (this.ws) this.ws.close();
  }
}
