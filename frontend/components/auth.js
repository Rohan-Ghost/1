import { AuthService } from './auth/auth-service.js';

function capitalize(word) {
  return word.charAt(0).toUpperCase() + word.slice(1).toLowerCase();
}

function isUsableProfileName(name, email) {
  const value = (name || '').trim();
  if (!value || value.includes('@')) return false;
  const localPart = (email || '').split('@')[0]?.toLowerCase() || '';
  return value.toLowerCase() !== localPart && value.toLowerCase() !== email.toLowerCase();
}

/** Derive a display name from an email only when explicit separators exist. */
export function displayNameFromEmail(email) {
  const local = (email || '').split('@')[0] || '';
  if (!local) return 'User';

  const delimited = local.split(/[._-]+/).filter(Boolean);
  if (delimited.length >= 2) return delimited.map(capitalize).join(' ');

  const camelParts = local.match(/[A-Z]?[a-z]+|[A-Z]+(?![a-z])|[0-9]+/g);
  if (camelParts && camelParts.length >= 2) return camelParts.map(capitalize).join(' ');

  return capitalize(local);
}

function resolveDisplayName(user) {
  const email = user.email || '';
  const oauthName = [user.givenName, user.familyName].filter(Boolean).join(' ').trim();
  if (oauthName) return oauthName;
  if (isUsableProfileName(user.name, email)) return user.name.trim();
  return displayNameFromEmail(email);
}

export function getAuthState() {
  const user = AuthService.getCurrentUser();
  if (!user) return { isAuthenticated: false, user: null };
  const name = resolveDisplayName(user);
  return { isAuthenticated: true, user: { ...user, name, initial: name.charAt(0).toUpperCase() } };
}

const AUTH_MODAL_IDS = {
  login: 'loginModal',
  signup: 'signupModal',
};

function normalizeAuthMode(mode) {
  return mode === 'signup' ? 'signup' : 'login';
}

/** Open the page-local auth modal when available. */
export function openAuthModal(mode = 'login') {
  const resolved = normalizeAuthMode(mode);
  const modalId = AUTH_MODAL_IDS[resolved];
  const modal = document.getElementById(modalId);

  if (modal && typeof window.openModal === 'function') {
    window.openModal(modalId);
    return true;
  }

  document.dispatchEvent(new CustomEvent('zappora:auth-open', {
    detail: { mode: resolved },
  }));
  return Boolean(modal);
}

/**
 * Start authentication.
 * Sign up opens the email registration modal (never silent OAuth login).
 * Log in opens the login modal when present, otherwise Google OAuth.
 */
export function startCognitoAuth(mode = 'login') {
  const resolved = normalizeAuthMode(mode);

  if (resolved === 'signup') {
    if (openAuthModal('signup')) return undefined;
    const home = document.querySelector('a[href*="index.html"]')?.getAttribute('href') || 'index.html';
    const target = new URL(home, window.location.href);
    target.searchParams.set('auth', 'signup');
    window.location.assign(target.toString());
    return undefined;
  }

  if (openAuthModal('login')) return undefined;
  return AuthService.loginWithGoogle();
}

export function logout() { return AuthService.logout(); }
