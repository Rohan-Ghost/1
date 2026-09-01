import { AuthService } from './auth/auth-service.js';
import { getHomeHref, getLoginHref } from './dashboard-paths.js';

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

/** iOS WebKit has known issues with fixed-position modals; use dedicated auth page. */
export function isIOSWebKit() {
  if (typeof navigator === 'undefined') return false;
  const ua = navigator.userAgent || '';
  const classicIOS = /iPad|iPhone|iPod/.test(ua);
  const iPadOS = navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1;
  return classicIOS || iPadOS;
}

function buildAuthPageUrl(mode = 'login', returnTo) {
  const url = new URL(getLoginHref(), window.location.href);
  if (mode === 'signup') url.searchParams.set('mode', 'signup');
  const target = returnTo || `${window.location.pathname}${window.location.search}${window.location.hash}`;
  if (target && !target.includes('/login') && !target.includes('/auth/login')) {
    url.searchParams.set('returnTo', target);
  }
  return url.toString();
}

export function navigateToAuthPage(mode = 'login', returnTo) {
  window.location.assign(buildAuthPageUrl(mode, returnTo));
}

/** Open the page-local auth modal when available. */
export function openAuthModal(mode = 'login') {
  if (isIOSWebKit()) {
    navigateToAuthPage(mode);
    return true;
  }

  const resolved = normalizeAuthMode(mode);
  const modalId = AUTH_MODAL_IDS[resolved];
  const modal = document.getElementById(modalId);

  if (modal && typeof window.openModal === 'function') {
    return window.openModal(modalId);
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

  if (isIOSWebKit()) {
    navigateToAuthPage(resolved);
    return undefined;
  }

  if (resolved === 'signup') {
    if (openAuthModal('signup')) return undefined;
    const target = new URL(getHomeHref(), window.location.href);
    target.searchParams.set('auth', 'signup');
    window.location.assign(target.toString());
    return undefined;
  }

  if (openAuthModal('login')) return undefined;
  return AuthService.loginWithGoogle();
}

export function logout() { return AuthService.logout(); }
