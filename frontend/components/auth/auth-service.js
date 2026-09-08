import { CognitoConfig } from './cognito-config.js';
import { createPkce } from './pkce.js';
import { StorageService } from './storage.js';
import { TokenManager } from './token-manager.js';

function cognitoError(error) { const messages = { UserNotFoundException: 'No account was found for that email.', NotAuthorizedException: 'Incorrect email or password.', UsernameExistsException: 'An account already exists for that email.', CodeMismatchException: 'The verification code is invalid.', ExpiredCodeException: 'The verification code has expired.' }; return new Error(messages[error?.__type?.split('#').pop()] || error?.message || 'Authentication could not be completed.'); }
async function userPool(action, body) { const response = await fetch(`https://cognito-idp.${CognitoConfig.region}.amazonaws.com/`, { method: 'POST', headers: { 'Content-Type': 'application/x-amz-json-1.1', 'X-Amz-Target': `AWSCognitoIdentityProviderService.${action}` }, body: JSON.stringify(body) }); const payload = await response.json().catch(() => ({})); if (!response.ok) throw cognitoError(payload); return payload; }
export const AuthService = Object.freeze({
  async loginWithGoogle(remember = true) { const pkce = await createPkce(); StorageService.savePending({ ...pkce, remember, createdAt: Date.now() }); const url = new URL(`${CognitoConfig.domain}/oauth2/authorize`); url.search = new URLSearchParams({ response_type: CognitoConfig.responseType, client_id: CognitoConfig.clientId, redirect_uri: CognitoConfig.redirectUri, scope: CognitoConfig.scopes.join(' '), identity_provider: CognitoConfig.identityProvider, code_challenge: pkce.challenge, code_challenge_method: 'S256', state: pkce.state, nonce: pkce.nonce }); window.location.assign(url); },
  async handleCallback() { const params = new URLSearchParams(window.location.search); const pending = StorageService.loadPending(); const failure = params.get('error'); if (failure) throw new Error(params.get('error_description') || 'Sign-in was cancelled or denied.'); if (!pending || !params.get('code') || params.get('state') !== pending.state || Date.now() - pending.createdAt > 600000) throw new Error('Your sign-in request is invalid or has expired. Please try again.'); const body = new URLSearchParams({ grant_type: 'authorization_code', client_id: CognitoConfig.clientId, code: params.get('code'), redirect_uri: CognitoConfig.redirectUri, code_verifier: pending.verifier }); const response = await fetch(`${CognitoConfig.domain}/oauth2/token`, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body }); const payload = await response.json().catch(() => ({})); StorageService.clearPending(); if (!response.ok) throw new Error(payload.error_description || 'The sign-in code is invalid or expired.'); const tokens = TokenManager.save(payload, pending.remember); if (tokens.profile.nonce !== pending.nonce) { TokenManager.logout(false); throw new Error('Unable to validate the sign-in response.'); } return tokens; },
  async loginWithEmail(email, password, remember = true) { const data = await userPool('InitiateAuth', { AuthFlow: 'USER_PASSWORD_AUTH', ClientId: CognitoConfig.clientId, AuthParameters: { USERNAME: email, PASSWORD: password } }); if (data.ChallengeName) throw new Error('Additional sign-in verification is required.'); return TokenManager.save({ access_token: data.AuthenticationResult.AccessToken, id_token: data.AuthenticationResult.IdToken, refresh_token: data.AuthenticationResult.RefreshToken, expires_in: data.AuthenticationResult.ExpiresIn }, remember); },
  signup(email, password, name) { return userPool('SignUp', { ClientId: CognitoConfig.clientId, Username: email, Password: password, UserAttributes: [{ Name: 'email', Value: email }, { Name: 'name', Value: name }] }); },
  confirmSignup(email, code) { return userPool('ConfirmSignUp', { ClientId: CognitoConfig.clientId, Username: email, ConfirmationCode: code }); },
  forgotPassword(email) { return userPool('ForgotPassword', { ClientId: CognitoConfig.clientId, Username: email }); },
  confirmForgotPassword(email, code, password) { return userPool('ConfirmForgotPassword', { ClientId: CognitoConfig.clientId, Username: email, ConfirmationCode: code, Password: password }); },
  resendVerificationCode(email) { return userPool('ResendConfirmationCode', { ClientId: CognitoConfig.clientId, Username: email }); },
  async refreshSession() { return TokenManager.refresh(); },
  async getApiToken() {
    const stored = StorageService.loadTokens();
    if (!stored) return null;
    if (stored.tokens.expiresAt > Date.now()) {
      return stored.tokens.idToken || stored.tokens.accessToken || null;
    }
    try {
      const refreshed = await TokenManager.refresh();
      return refreshed.idToken || refreshed.accessToken || null;
    } catch {
      return null;
    }
  },
  logout() { TokenManager.logout(); },
  getCurrentUser() { return TokenManager.load()?.profile || null; },
  isAuthenticated() { return Boolean(TokenManager.load()); },
  getAccessToken() { return TokenManager.load()?.accessToken || null; },
  getIdToken() { return TokenManager.load()?.idToken || null; },
});
