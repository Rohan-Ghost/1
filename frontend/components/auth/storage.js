const KEY = 'zappora.auth.tokens';
const PENDING_KEY = 'zappora.auth.pending';

function store(remember) { return remember ? localStorage : sessionStorage; }
export const StorageService = Object.freeze({
  saveTokens(tokens, remember = true) { this.clearTokens(); store(remember).setItem(KEY, JSON.stringify(tokens)); },
  loadTokens() { for (const source of [sessionStorage, localStorage]) { try { const value = source.getItem(KEY); if (value) return { tokens: JSON.parse(value), remember: source === localStorage }; } catch { this.clearTokens(); } } return null; },
  clearTokens() { sessionStorage.removeItem(KEY); localStorage.removeItem(KEY); },
  savePending(value) { sessionStorage.setItem(PENDING_KEY, JSON.stringify(value)); },
  loadPending() { try { const value = sessionStorage.getItem(PENDING_KEY); return value ? JSON.parse(value) : null; } catch { return null; } },
  clearPending() { sessionStorage.removeItem(PENDING_KEY); },
});
