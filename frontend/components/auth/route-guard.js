import { AuthService } from './auth-service.js';
export function requireAuthentication() { if (!AuthService.isAuthenticated()) { window.location.replace('/deploy/deploy.html'); return false; } return true; }
