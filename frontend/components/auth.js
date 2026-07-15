/** Shared access to the existing Cognito hosted-UI session. */
const COGNITO = Object.freeze({
  domain: 'https://us-east-1xdvmk9lbo.auth.us-east-1.amazoncognito.com',
  clientId: '5vok0mjjmscsri1nt8bdnrop1d',
});
const TOKEN_KEY = 'zappora_auth_token';

function parseJwt(token) {
  try {
    const encoded = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
    return JSON.parse(decodeURIComponent(atob(encoded).split('').map((character) =>
      `%${character.charCodeAt(0).toString(16).padStart(2, '0')}`).join('')));
  } catch { return null; }
}

export function getAuthState() {
  const token = localStorage.getItem(TOKEN_KEY);
  const claims = token ? parseJwt(token) : null;
  if (!claims || (claims.exp && Date.now() >= claims.exp * 1000)) {
    if (token) localStorage.removeItem(TOKEN_KEY);
    return { isAuthenticated: false, user: null };
  }
  const name = claims.name || claims.given_name || claims.email || 'User';
  return { isAuthenticated: true, user: { name, email: claims.email || '', initial: name.charAt(0).toUpperCase() } };
}

export function startCognitoAuth(mode = 'login') {
  const endpoint = mode === 'signup' ? 'signup' : 'login';
  const returnUrl = `${window.location.origin}/`;
  const url = new URL(`${COGNITO.domain}/${endpoint}`);
  url.search = new URLSearchParams({ client_id: COGNITO.clientId, response_type: 'token', scope: 'email openid profile', redirect_uri: returnUrl });
  window.location.assign(url.toString());
}

export function logout() {
  localStorage.removeItem(TOKEN_KEY);
  window.dispatchEvent(new CustomEvent('zappora:auth-change'));
}
