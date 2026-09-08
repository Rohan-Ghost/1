import { AuthService } from '../components/auth/auth-service.js';
import { getAuthState } from '../components/auth.js';
import { getHomeHref } from '../components/dashboard-paths.js';
import {
  clearAdminAuthRedirectGuard,
  clearInvalidAuthSession,
  ensurePlatformSession,
  fetchPlatformOpsCatalog,
  isAllowlistedAdminEmail,
  redirectToPlatformLogin,
  verifyPlatformAdminAccess,
} from '../components/platform-admin.js';
import { createAdminConsole } from './admin-console.js';

const root = document.getElementById('admin-root');
const POLL_MS = 30000;

let pollTimer = null;
let consoleApi = null;

function renderGate({ title, message, email = '', primaryLabel, primaryHref, secondaryLabel, secondaryAction }) {
  consoleApi = null;
  root.innerHTML = `
    <div class="admin-gate">
      <div class="admin-gate__panel">
        <div class="admin-brand admin-brand--center">zappora <span>ops</span></div>
        <h1>${escapeHtml(title)}</h1>
        <p>${escapeHtml(message)}</p>
        ${email ? `<p class="admin-session-email">Signed in as <strong>${escapeHtml(email)}</strong></p>` : ''}
        <div class="admin-gate-actions">
          ${primaryHref ? `<a href="${escapeHtml(primaryHref)}" class="btn btn--primary">${escapeHtml(primaryLabel)}</a>` : ''}
          ${secondaryLabel ? `<button type="button" class="btn btn--ghost" id="admin-gate-secondary">${escapeHtml(secondaryLabel)}</button>` : ''}
        </div>
      </div>
    </div>`;

  document.getElementById('admin-gate-secondary')?.addEventListener('click', secondaryAction);
}

function escapeHtml(value) {
  return String(value ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function renderAccessDenied(message, email = '') {
  renderGate({
    title: 'Access restricted',
    message,
    email,
    primaryLabel: 'Back to Zappora',
    primaryHref: getHomeHref(),
    secondaryLabel: 'Switch account',
    secondaryAction: () => AuthService.logout(),
  });
}

function renderSessionIssue(message) {
  const user = getAuthState().user || AuthService.getCurrentUser();
  consoleApi = null;
  root.innerHTML = `
    <div class="admin-gate">
      <div class="admin-gate__panel">
        <div class="admin-brand admin-brand--center">zappora <span>ops</span></div>
        <h1>Session needs attention</h1>
        <p>${escapeHtml(message)}</p>
        ${user?.email ? `<p class="admin-session-email">Signed in as <strong>${escapeHtml(user.email)}</strong></p>` : ''}
        <div class="admin-gate-actions">
          <button type="button" class="btn btn--primary" id="admin-retry">Retry</button>
          <button type="button" class="btn btn--ghost" id="admin-signin-again">Sign in again</button>
        </div>
      </div>
    </div>`;
  document.getElementById('admin-retry')?.addEventListener('click', () => init(true));
  document.getElementById('admin-signin-again')?.addEventListener('click', () => redirectToPlatformLogin());
}

function startPolling() {
  stopPolling();
  pollTimer = setInterval(async () => {
    try {
      await consoleApi?.refresh(false);
    } catch (error) {
      console.warn('[Platform Admin] background refresh failed:', error);
    }
  }, POLL_MS);
}

function stopPolling() {
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = null;
}

async function bootstrap() {
  const user = getAuthState().user || AuthService.getCurrentUser();
  const access = await verifyPlatformAdminAccess(user);

  if (!access.allowed) {
    if (access.reason === 'not_allowlisted') {
      renderAccessDenied(
        'This console is restricted to allowlisted Zappora platform operators.',
        user?.email,
      );
      return;
    }
    if (access.reason === 'no_token' || access.reason === 'api_auth_failed') {
      clearInvalidAuthSession();
      const redirected = redirectToPlatformLogin();
      if (!redirected) {
        renderSessionIssue(
          access.error
            || 'Your Zappora session is missing or invalid. Sign in again with Cognito to load live telemetry.',
        );
      }
      return;
    }
    renderAccessDenied('Unable to verify platform admin access.', user?.email);
    return;
  }

  consoleApi = createAdminConsole({
    root,
    admin: access.admin,
    fetchCatalog: fetchPlatformOpsCatalog,
    onLogout: () => {
      stopPolling();
      AuthService.logout();
    },
  });

  consoleApi.mount();

  try {
    await consoleApi.refresh(false);
    startPolling();
    clearAdminAuthRedirectGuard();
  } catch (error) {
    const message = String(error.message || '').toLowerCase();
    if (message.includes('not authorized') || message.includes('allowlist')) {
      renderAccessDenied(error.message, user?.email);
      stopPolling();
      return;
    }
    if (message.includes('sign in') || message.includes('401') || message.includes('403')) {
      clearInvalidAuthSession();
      stopPolling();
      redirectToPlatformLogin();
      return;
    }
    startPolling();
  }
}

async function init(isRetry = false) {
  if (!isRetry) document.body.classList.add('admin-loading');

  const hasSession = await ensurePlatformSession();
  const user = getAuthState().user || AuthService.getCurrentUser();

  if (!hasSession) {
    clearInvalidAuthSession();
    const redirected = redirectToPlatformLogin();
    if (!redirected) {
      renderSessionIssue('Sign in with your allowlisted Zappora account to open the operations console.');
    }
    document.body.classList.remove('admin-loading');
    return;
  }

  if (!isAllowlistedAdminEmail(user?.email)) {
    renderAccessDenied(
      'This console is restricted to allowlisted Zappora platform operators.',
      user?.email,
    );
    document.body.classList.remove('admin-loading');
    return;
  }

  try {
    await bootstrap();
    document.body.classList.remove('admin-loading');
  } catch (error) {
    console.error('[Platform Admin] bootstrap failed:', error);
    document.body.classList.remove('admin-loading');
    renderSessionIssue(error.message || 'Could not load platform admin telemetry.');
  }
}

init();
window.addEventListener('beforeunload', stopPolling);
