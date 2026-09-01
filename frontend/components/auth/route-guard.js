import { AuthService } from './auth-service.js';
import { getLoginHref } from '../dashboard-paths.js';

const RETURN_KEY = 'zappora_auth_return';

export function storeAuthReturnTarget(target) {
  try {
    sessionStorage.setItem(RETURN_KEY, target);
  } catch {
    /* ignore */
  }
}

export function consumeAuthReturnTarget() {
  try {
    const value = sessionStorage.getItem(RETURN_KEY) || '';
    sessionStorage.removeItem(RETURN_KEY);
    return value;
  } catch {
    return '';
  }
}

export function requireAuthentication() {
  if (!AuthService.isAuthenticated()) {
    const returnTo = `${window.location.pathname}${window.location.search}${window.location.hash}`;
    storeAuthReturnTarget(returnTo);
    const loginUrl = new URL(getLoginHref(), window.location.href);
    loginUrl.searchParams.set('returnTo', returnTo);
    window.location.replace(loginUrl.toString());
    return false;
  }
  return true;
}
