import { AuthService } from '../components/auth/auth-service.js';
import {
  consumeAuthReturnTarget,
  storeAuthReturnTarget,
} from '../components/auth/route-guard.js';
import { getHomeHref } from '../components/dashboard-paths.js';

const params = new URLSearchParams(window.location.search);
const pathHint = window.location.pathname.toLowerCase();
const mode = params.get('mode') === 'signup' || pathHint.includes('signup') ? 'signup' : 'login';
const returnToParam = params.get('returnTo') || '';

function showToast(message) {
  const toast = document.getElementById('authToast');
  if (!toast) return;
  toast.textContent = message;
  toast.classList.add('is-visible');
  window.setTimeout(() => toast.classList.remove('is-visible'), 3000);
}

function resolveReturnTarget() {
  if (returnToParam) {
    try {
      return decodeURIComponent(returnToParam);
    } catch {
      return returnToParam;
    }
  }
  return consumeAuthReturnTarget();
}

function redirectAfterAuth() {
  const target = resolveReturnTarget();
  if (target) {
    window.location.replace(target);
    return;
  }
  window.location.replace(getHomeHref());
}

function setMode(nextMode) {
  const isSignup = nextMode === 'signup';
  document.getElementById('loginPanel')?.classList.toggle('hidden', isSignup);
  document.getElementById('signupPanel')?.classList.toggle('hidden', !isSignup);
  document.title = isSignup ? 'Create account | Zappora' : 'Log in | Zappora';
}

function showSignupVerificationStep(email) {
  document.getElementById('signupForm')?.classList.add('hidden');
  document.getElementById('signupVerifyPanel')?.classList.remove('hidden');
  const label = document.getElementById('signupVerifyEmail');
  if (label) label.textContent = email;
  const title = document.querySelector('#signupPanel h1');
  if (title) title.textContent = 'Verify your email';
}

function bindForms() {
  document.getElementById('googleLoginBtn')?.addEventListener('click', () => {
    AuthService.loginWithGoogle();
  });
  document.getElementById('googleSignupBtn')?.addEventListener('click', () => {
    AuthService.loginWithGoogle();
  });

  document.getElementById('showSignupBtn')?.addEventListener('click', () => setMode('signup'));
  document.getElementById('showLoginBtn')?.addEventListener('click', () => setMode('login'));

  document.getElementById('loginForm')?.addEventListener('submit', async (event) => {
    event.preventDefault();
    const email = document.getElementById('loginEmail')?.value?.trim();
    const password = document.getElementById('loginPassword')?.value || '';
    try {
      await AuthService.loginWithEmail(email, password);
      showToast('Welcome back.');
      redirectAfterAuth();
    } catch (err) {
      showToast(err?.message || 'Login failed.');
    }
  });

  document.getElementById('signupForm')?.addEventListener('submit', async (event) => {
    event.preventDefault();
    const name = document.getElementById('signupName')?.value?.trim();
    const email = document.getElementById('signupEmail')?.value?.trim();
    const password = document.getElementById('signupPassword')?.value || '';
    if (password.length < 8) {
      showToast('Password must be at least 8 characters.');
      return;
    }
    try {
      await AuthService.signup(email, password, name);
      window.__zapporaPendingSignup = { email, password, name };
      showSignupVerificationStep(email);
      showToast('Verification code sent. Check your email.');
    } catch (err) {
      showToast(err?.message || 'Sign up failed.');
    }
  });

  document.getElementById('signupVerifySubmit')?.addEventListener('click', async () => {
    const pending = window.__zapporaPendingSignup;
    const code = document.getElementById('signupVerifyCode')?.value?.trim();
    if (!pending?.email || !code) {
      showToast('Enter the verification code from your email.');
      return;
    }
    try {
      await AuthService.confirmSignup(pending.email, code);
      await AuthService.loginWithEmail(pending.email, pending.password);
      window.__zapporaPendingSignup = null;
      showToast('Account verified. Welcome to Zappora.');
      redirectAfterAuth();
    } catch (err) {
      showToast(err?.message || 'Verification failed.');
    }
  });

  document.getElementById('signupResendCode')?.addEventListener('click', async () => {
    const email = window.__zapporaPendingSignup?.email;
    if (!email) return;
    try {
      await AuthService.resendVerificationCode(email);
      showToast('A new verification code was sent.');
    } catch (err) {
      showToast(err?.message || 'Could not resend code.');
    }
  });
}

function init() {
  if (returnToParam) {
    storeAuthReturnTarget(decodeURIComponent(returnToParam));
    document.body.classList.add('auth-checking');
  }

  void (async () => {
    let authed = AuthService.isAuthenticated();
    if (!authed) {
      try {
        authed = Boolean(await AuthService.getApiToken());
      } catch {
        authed = false;
      }
    }
    if (authed) {
      document.body.classList.add('auth-redirecting');
      await AuthService.getApiToken().catch(() => null);
      redirectAfterAuth();
      return;
    }

    document.body.classList.remove('auth-checking');
    setMode(mode);
    bindForms();
  })();
}

init();
