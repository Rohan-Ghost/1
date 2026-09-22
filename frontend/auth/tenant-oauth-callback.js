/**
 * Platform OAuth relay — Cognito redirects here; we exchange code via tenant API
 * and return the user to their business app (Amplify / custom domain).
 */
function decodeState(raw) {
  if (!raw) return {};
  try {
    const padded = raw + '='.repeat((4 - (raw.length % 4)) % 4);
    return JSON.parse(atob(padded.replace(/-/g, '+').replace(/_/g, '/')));
  } catch {
    return {};
  }
}

function sessionKey(tenantId) {
  return `zappora_session_${tenantId || 'default'}`;
}

async function exchangeViaTenantApi(apiUrl, code, redirectUri) {
  const base = apiUrl.replace(/\/$/, '');
  const res = await fetch(`${base}/auth/oauth/callback`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ code, redirectUri }),
  });
  if (!res.ok) {
    const text = await res.text();
    let message = text || `OAuth callback failed (${res.status})`;
    try {
      const parsed = JSON.parse(text);
      message = parsed.error || parsed.message || message;
    } catch {
      /* plain text error body */
    }
    throw new Error(message);
  }
  return res.json();
}

async function main() {
  const status = document.getElementById('status');
  const params = new URLSearchParams(window.location.search);
  const code = params.get('code');
  const stateRaw = params.get('state');
  const error = params.get('error_description') || params.get('error');

  if (error) {
    status.textContent = error;
    return;
  }
  if (!code) {
    status.textContent = 'Missing authorization code.';
    return;
  }

  const state = decodeState(stateRaw);
  const returnUrl = state.returnUrl || state.return_url || '';
  const apiUrl = state.apiUrl || '';
  const tenantId = state.tenantId || state.tenant_id || '';
  const redirectUri = `${window.location.origin}${window.location.pathname}`;

  if (!apiUrl) {
    status.textContent = 'OAuth state missing tenant API URL.';
    return;
  }

  try {
    status.textContent = 'Verifying your account…';
    const result = await exchangeViaTenantApi(apiUrl, code, redirectUri);
    const user = {
      email: result.email,
      name: result.name,
      role: result.role || 'customer',
      id: result.userSub || result.email,
    };
    const session = {
      user,
      token: result.idToken || result.accessToken,
      expiresAt: Date.now() + (result.expiresIn || 3600) * 1000,
    };
    const relay = {
      user,
      token: session.token,
      expiresAt: session.expiresAt,
      tenantId,
    };
    if (tenantId) {
      try {
        localStorage.setItem(sessionKey(tenantId), JSON.stringify(session));
      } catch (_) { /* ignore */ }
    }
    status.textContent = 'Success! Redirecting to your app…';
    const target = returnUrl || '/';
    const url = new URL(target, window.location.origin);
    url.searchParams.set('zappora_oauth', '1');
    const relayPayload = btoa(unescape(encodeURIComponent(JSON.stringify(relay))))
      .replace(/\+/g, '-')
      .replace(/\//g, '_')
      .replace(/=+$/g, '');
    url.hash = `zappora_session=${relayPayload}`;
    window.location.replace(url.toString());
  } catch (err) {
    status.textContent = err.message || 'Sign-in failed. Please close this window and try again.';
  }
}

main();
