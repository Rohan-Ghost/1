import { AuthService } from './auth/auth-service.js';

function capitalize(word) {
  return word.charAt(0).toUpperCase() + word.slice(1).toLowerCase();
}

function splitConcatenatedName(local) {
  if (!/^[a-z]+$/.test(local) || local.length < 8) return null;
  for (let i = 4; i <= Math.min(7, local.length - 3); i += 1) {
    const first = local.slice(0, i);
    const last = local.slice(i);
    if (last.length >= 3) return `${capitalize(first)} ${capitalize(last)}`;
  }
  return null;
}

/** Derive a display name from an email when Cognito/Google does not provide one. */
export function displayNameFromEmail(email) {
  const local = (email || '').split('@')[0] || '';
  if (!local) return 'User';

  const delimited = local.split(/[._-]+/).filter(Boolean);
  if (delimited.length >= 2) return delimited.map(capitalize).join(' ');

  const camelParts = local.match(/[A-Z]?[a-z]+|[A-Z]+(?![a-z])|[0-9]+/g);
  if (camelParts && camelParts.length >= 2) return camelParts.map(capitalize).join(' ');

  const concatenated = splitConcatenatedName(local.toLowerCase());
  if (concatenated) return concatenated;

  return capitalize(local);
}

function resolveDisplayName(user) {
  const email = user.email || '';
  const storedName = (user.name || '').trim();
  if (storedName && storedName !== email && !storedName.includes('@')) return storedName;
  return displayNameFromEmail(email);
}

export function getAuthState() {
  const user = AuthService.getCurrentUser();
  if (!user) return { isAuthenticated: false, user: null };
  const name = resolveDisplayName(user);
  return { isAuthenticated: true, user: { ...user, name, initial: name.charAt(0).toUpperCase() } };
}

export function startCognitoAuth() { return AuthService.loginWithGoogle(); }
export function logout() { return AuthService.logout(); }
