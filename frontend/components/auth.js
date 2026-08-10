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

export function startCognitoAuth() { return AuthService.loginWithGoogle(); }
export function logout() { return AuthService.logout(); }
