export const CognitoConfig = Object.freeze({
  domain: 'https://us-east-1xdvmk9lbo.auth.us-east-1.amazoncognito.com',
  clientId: '5vok0mjjmscsri1nt8bdnrop1d',
  userPoolId: 'us-east-1_xdvmk9lbo',
  region: 'us-east-1',
  redirectUri: `${window.location.origin}/auth/callback.html`,
  logoutUri: `${window.location.origin}/`,
  scopes: ['openid', 'email', 'profile'],
  responseType: 'code',
  identityProvider: 'Google',
});
