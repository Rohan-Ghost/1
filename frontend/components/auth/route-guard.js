import { AuthService } from './auth-service.js';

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

function homeLoginPath() {
  const path = window.location.pathname.replace(/\\/g, '/');
  if (path.includes('/dashboard/') || path.includes('/deploy/') || path.includes('/auth/')) {
    return '../index.html';
  }
  return 'index.html';
}

export function requireAuthentication() {
  if (!AuthService.isAuthenticated()) {
    const returnTo = `${window.location.pathname}${window.location.search}${window.location.hash}`;
    storeAuthReturnTarget(returnTo);
    const encoded = encodeURIComponent(returnTo);
    window.location.replace(`${homeLoginPath()}?auth=required&returnTo=${encoded}`);
    return false;
  }
  return true;
}
