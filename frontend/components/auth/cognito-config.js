export const CognitoConfig = Object.freeze({
  domain: 'https://us-east-1nwnxiraue.auth.us-east-1.amazoncognito.com',
  clientId: '4vm9814rt21oh6b2doagrpo7rg',
  userPoolId: 'us-east-1_NwnXIRaUe',
  region: 'us-east-1',
  redirectUri: `${window.location.origin}/auth/callback.html`,
  logoutUri: `${window.location.origin}/`,
  scopes: ['openid', 'email', 'profile'],
  responseType: 'code',
  identityProvider: 'Google',
});
