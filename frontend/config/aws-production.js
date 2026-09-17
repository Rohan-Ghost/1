/**
 * Zappora production AWS resource map — us-east-1.
 * Override any value via window.ZAPPORA_AWS_OVERRIDES before this script loads.
 */
(function (global) {
  'use strict';

  const BASE = {
    region: 'us-east-1',
    productionUrl: 'https://zappora.co',
    apiGateway: {
      name: 'Razorpay-Webhook-API',
      id: 'umb7hbo965',
      type: 'HTTP',
      baseUrl: 'https://umb7hbo965.execute-api.us-east-1.amazonaws.com',
      stage: '$default',
      accountId: '386441242657',
    },
    previewApi: {
      baseUrl: 'https://z3z8pdtgt5.execute-api.us-east-1.amazonaws.com/prod-rest-api',
    },
    stepFunctions: {
      previewPipeline: 'sf1-zappora-preview-pipeline-final',
      productionDeployment: 'sf2-production-deployment-v2',
      productionDeploymentV1: 'sf2-production-deployment',
    },
    amplify: {
      appId: 'd20kfrefzf4l9a',
    },
    cloudFront: {
      distributionIds: ['E3QNG00FON1BAQ', 'ER5V9LFDEN3K4'],
    },
    route53: {
      hostedZoneId: 'Z03371671AGZU0W8II65W',
    },
    cognito: {
      region: 'us-east-1',
      userPoolId: 'us-east-1_QV5rdAsN8',
      appClientId: '3g82kingkpkr5r3tiavl3ar6p6',
      domain: 'https://us-east-1qv5rdasn8.auth.us-east-1.amazoncognito.com',
    },
    razorpay: {
      keyId: 'rzp_test_TJLXeQ9lhCbg0O',
    },
  };

  function deepMerge(target, source) {
    if (!source || typeof source !== 'object') return target;
    const output = { ...target };
    Object.keys(source).forEach((key) => {
      if (source[key] && typeof source[key] === 'object' && !Array.isArray(source[key])) {
        output[key] = deepMerge(target[key] || {}, source[key]);
      } else {
        output[key] = source[key];
      }
    });
    return output;
  }

  const config = deepMerge(BASE, global.ZAPPORA_AWS_OVERRIDES || {});
  const stage = String(config.apiGateway.stage || '$default').replace(/^\//, '');
  const base = String(config.apiGateway.baseUrl).replace(/\/$/, '');
  const apiRoot = stage === '$default' ? base : `${base}/${stage}`;

  global.ZapporaAWSConfig = Object.freeze({
    ...config,
    getApiUrl() {
      return apiRoot;
    },
    getPaymentsUrl() {
      return `${apiRoot}/payments/create-order`;
    },
    getDeployApiBase() {
      return `${apiRoot}/api/v1`;
    },
    getPreviewApiBase() {
      return String(config.previewApi.baseUrl).replace(/\/$/, '');
    },
    getPreviewStatusUrl() {
      return `${this.getPreviewApiBase()}/status`;
    },
    getPreviewGenerateUrl() {
      return `${this.getPreviewApiBase()}/generate`;
    },
    getPreviewProxyUrl() {
      return `${this.getDeployApiBase()}/preview/proxy`;
    },
    getUnifiedPreviewStatusUrl() {
      return `${this.getDeployApiBase()}/preview/status`;
    },
  });

  if (!global.ZAPPORA_API_URL) {
    global.ZAPPORA_API_URL = apiRoot;
  }
})(typeof window !== 'undefined' ? window : globalThis);
