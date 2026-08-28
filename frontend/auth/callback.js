import { AuthService } from '../components/auth/auth-service.js';
import { consumeAuthReturnTarget } from '../components/auth/route-guard.js';
import { getHomeHref } from '../components/dashboard-paths.js';

const status = document.getElementById('status');

function defaultHome() {
  return getHomeHref();
}

AuthService.handleCallback()
  .then(() => {
    const returnTo = consumeAuthReturnTarget();
    window.location.replace(returnTo || defaultHome());
  })
  .catch((error) => {
    status.textContent = error.message;
  });
