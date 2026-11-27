export const CognitoConfig = Object.freeze({
  domain: 'https://zappora-platform.auth.us-east-1.amazoncognito.com',
  clientId: '1ri1h4pb0qa5rs4393l3dvqqs8',
  userPoolId: 'us-east-1_d1mpo310K',
  region: 'us-east-1',
  redirectUri: `${window.location.origin}/auth/callback.html`,
  logoutUri: `${window.location.origin}/home`,
  scopes: ['openid', 'email', 'profile'],
  responseType: 'code',
  identityProvider: 'Google',
});
