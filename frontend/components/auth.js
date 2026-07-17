import { AuthService } from './auth/auth-service.js';

export function getAuthState() {
  const user = AuthService.getCurrentUser();
  return { isAuthenticated: Boolean(user), user: user && { ...user, initial: user.name.charAt(0).toUpperCase() } };
}

export function startCognitoAuth() { return AuthService.loginWithGoogle(); }
export function logout() { return AuthService.logout(); }
