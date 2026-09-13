import { CognitoConfig } from './cognito-config.js';
import { StorageService } from './storage.js';

let refreshTimer;
let refreshInFlight = null;

function decode(token) { try { return JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))); } catch { return {}; } }
function normalise(payload, previous) { const idToken = payload.id_token || previous?.idToken; const claims = decode(idToken); const expiresAt = Date.now() + Number(payload.expires_in || 3600) * 1000; const givenName = claims.given_name || ''; const familyName = claims.family_name || ''; const fullName = claims.name || [givenName, familyName].filter(Boolean).join(' '); return { accessToken: payload.access_token || previous?.accessToken, idToken, refreshToken: payload.refresh_token || previous?.refreshToken, expiresAt, profile: { sub: claims.sub, email: claims.email || '', givenName, familyName, name: fullName || claims.email || 'User', nonce: claims.nonce } }; }

async function refreshTokens() {
  const saved = StorageService.loadTokens();
  if (!saved?.tokens.refreshToken) throw new Error('Your sign-in session has expired.');
  const body = new URLSearchParams({ grant_type: 'refresh_token', client_id: CognitoConfig.clientId, refresh_token: saved.tokens.refreshToken });
  const response = await fetch(`${CognitoConfig.domain}/oauth2/token`, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body });
  if (!response.ok) throw new Error('Unable to refresh your sign-in session.');
  const tokens = normalise(await response.json(), saved.tokens);
  StorageService.saveTokens(tokens, saved.remember);
  schedule();
  return tokens;
}

async function refresh() {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = refreshTokens().finally(() => {
    refreshInFlight = null;
  });
  return refreshInFlight;
}

function schedule() { clearTimeout(refreshTimer); const saved = StorageService.loadTokens(); if (!saved) return; const delay = Math.max(0, saved.tokens.expiresAt - Date.now() - 300000); refreshTimer = setTimeout(() => refresh().catch(() => TokenManager.logout(false)), delay); }

export const TokenManager = Object.freeze({
  save(payload, remember = true, previous) { const tokens = normalise(payload, previous); StorageService.saveTokens(tokens, remember); schedule(); return tokens; },
  load() {
    const saved = StorageService.loadTokens();
    if (!saved) return null;
    if (saved.tokens.expiresAt <= Date.now()) {
      refresh().catch(() => this.logout(false));
      return null;
    }
    schedule();
    return saved.tokens;
  },
  refresh,
  schedule,
  logout(redirect = true) {
    clearTimeout(refreshTimer);
    refreshInFlight = null;
    StorageService.clearTokens();
    if (!redirect) return;
    const logoutUri = String(CognitoConfig.logoutUri || `${window.location.origin}/home`).replace(/\/+$/, '') || `${window.location.origin}/home`;
    const url = new URL(`${CognitoConfig.domain}/logout`);
    url.search = new URLSearchParams({ client_id: CognitoConfig.clientId, logout_uri: logoutUri });
    window.location.assign(url);
  },
});
