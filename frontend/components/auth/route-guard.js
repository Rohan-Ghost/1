import { AuthService } from './auth-service.js';

export function requireAuthentication() {
  if (!AuthService.isAuthenticated()) {
    const returnTo = encodeURIComponent(`${window.location.pathname}${window.location.search}${window.location.hash}`);
    const deployPath = window.location.pathname.includes('/dashboard/')
      ? '../deploy/deploy.html'
      : window.location.pathname.includes('/deploy/')
        ? './deploy.html'
        : 'deploy/deploy.html';
    window.location.replace(`${deployPath}?auth=required&returnTo=${returnTo}`);
    return false;
  }
  return true;
}
