/**
 * Zappora Amplify backend — configuration outputs only.
 *
 * Production API Gateway (HTTP API umb7hbo965) and Lambda live in account 386441242657.
 * Do NOT deploy Lambda, API Gateway, or DynamoDB into account 723619975529.
 * Update the existing Lambda behind umb7hbo965 with zappora-backend/package code + env vars.
 */
import { defineBackend } from "@aws-amplify/backend";

const productionApiBase =
  process.env.ZAPPORA_API_BASE_URL ??
  "https://umb7hbo965.execute-api.us-east-1.amazonaws.com";

const apiRoot = productionApiBase.replace(/\/$/, "");

export const backend = defineBackend({});

backend.addOutput({
  custom: {
    apiUrl: `${apiRoot}/`,
    apiId: "umb7hbo965",
    apiType: "HTTP",
    productionAccountId: "386441242657",
    signupUrl: `${apiRoot}/signup`,
    deployApiUrl: `${apiRoot}/api/v1`,
    paymentsUrl: `${apiRoot}/payments/create-order`,
    webhookUrl: `${apiRoot}/webhooks/razorpay`,
    note:
      "Wire zappora-backend to the Lambda integrated with HTTP API umb7hbo965 in 386441242657",
  },
});
