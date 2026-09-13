export const CognitoConfig = Object.freeze({
  domain: 'https://us-east-1qv5rdasn8.auth.us-east-1.amazoncognito.com',
  clientId: '3g82kingkpkr5r3tiavl3ar6p6',
  userPoolId: 'us-east-1_QV5rdAsN8',
  region: 'us-east-1',
  redirectUri: `${window.location.origin}/auth/callback.html`,
  logoutUri: `${window.location.origin}/home`,
  scopes: ['openid', 'email', 'profile'],
  responseType: 'code',
  identityProvider: 'Google',
});
