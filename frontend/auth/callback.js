import { AuthService } from '../components/auth/auth-service.js';
const status = document.getElementById('status');
AuthService.handleCallback().then(() => window.location.replace('/deploy/deploy.html')).catch((error) => { status.textContent = error.message; });
