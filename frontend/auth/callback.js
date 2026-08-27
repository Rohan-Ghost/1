import { AuthService } from '../components/auth/auth-service.js';
import { consumeAuthReturnTarget } from '../components/auth/route-guard.js';

const status = document.getElementById('status');

function defaultHome() {
  return window.location.pathname.includes('/auth/') ? '../index.html' : '/';
}

AuthService.handleCallback()
  .then(() => {
    const returnTo = consumeAuthReturnTarget();
    window.location.replace(returnTo || defaultHome());
  })
  .catch((error) => {
    status.textContent = error.message;
  });
