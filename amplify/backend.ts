import { defineBackend } from "@aws-amplify/backend";
import { Stack, Duration, CfnOutput } from "aws-cdk-lib";
import {
  Table,
  AttributeType,
  BillingMode,
} from "aws-cdk-lib/aws-dynamodb";
import {
  Function,
  Runtime,
  Code,
} from "aws-cdk-lib/aws-lambda";
import {
  RestApi,
  LambdaIntegration,
  Cors,
  AuthorizationType,
} from "aws-cdk-lib/aws-apigateway";
import { ServicePrincipal } from "aws-cdk-lib/aws-iam";

export const backend = defineBackend({});

const stack = backend.createStack("zappora-stack");

// ─────────────────────────────────────────────────────────────────────────────
// 1. DynamoDB tables
// ─────────────────────────────────────────────────────────────────────────────

// Early-access signups (pre-existing)
const earlyAccessTable = new Table(stack, "EarlyAccess", {
  partitionKey: { name: "email", type: AttributeType.STRING },
  billingMode: BillingMode.PAY_PER_REQUEST,
});

// Plans catalog — partition key: plan_id (String)
// Seed with your plan records via the AWS Console or a custom resource.
// Example item:
//   { plan_id: "business_monthly", plan_name: "Business Monthly",
//     amount: 99900, currency: "INR", billing_period: "monthly", metadata: {} }
const plansTable = new Table(stack, "PlansTable", {
  partitionKey: { name: "plan_id", type: AttributeType.STRING },
  billingMode: BillingMode.PAY_PER_REQUEST,
});

// Payments ledger — partition key: payment_id (String)
const paymentsTable = new Table(stack, "PaymentsTable", {
  partitionKey: { name: "payment_id", type: AttributeType.STRING },
  billingMode: BillingMode.PAY_PER_REQUEST,
});

// ─────────────────────────────────────────────────────────────────────────────
// 2. Lambda — existing signup / supervisor function
// ─────────────────────────────────────────────────────────────────────────────
const zapporaFunction = new Function(stack, "ZapporaFunction", {
  runtime: Runtime.PYTHON_3_10,
  handler: "api/entry.lambda_handler",
  code: Code.fromAsset("zappora-backend"),
  timeout: Duration.seconds(30),
  environment: {
    TABLE_NAME: earlyAccessTable.tableName,
  },
});

earlyAccessTable.grantReadWriteData(zapporaFunction);

// ─────────────────────────────────────────────────────────────────────────────
// 3. Lambda — order creation function (new)
//
//    Handler: api/create_order.lambda_handler
//    Requires the following environment variables to be set AFTER deploy:
//      RAZORPAY_KEY_ID        — Razorpay dashboard → API Keys
//      RAZORPAY_KEY_SECRET    — Razorpay dashboard → API Keys
//      COGNITO_APP_CLIENT_ID  — Cognito User Pool → App clients
//      ALLOWED_ORIGIN         — e.g. https://app.zappora.co (tighten in prod)
//
//    COGNITO_USER_POOL_ID and COGNITO_REGION are injected automatically below.
// ─────────────────────────────────────────────────────────────────────────────

// NOTE: Replace these placeholder values with your actual Cognito details.
// They are read from environment at deploy time so no secrets live in code.
const COGNITO_USER_POOL_ID = process.env.COGNITO_USER_POOL_ID ?? "us-east-1_NwnXIRaUe";
const COGNITO_REGION       = process.env.COGNITO_REGION       ?? "us-east-1";
const COGNITO_APP_CLIENT_ID = process.env.COGNITO_APP_CLIENT_ID ?? "3g82kingkpkr5r3tiavl3ar6p6";

const createOrderFunction = new Function(stack, "CreateOrderFunction", {
  runtime: Runtime.PYTHON_3_10,
  handler: "api/create_order.lambda_handler",
  code: Code.fromAsset("zappora-backend"),
  timeout: Duration.seconds(29),  // API GW HTTP default is 29 s
  environment: {
    PLANS_TABLE:            plansTable.tableName,
    PAYMENTS_TABLE:         paymentsTable.tableName,
    COGNITO_USER_POOL_ID:   COGNITO_USER_POOL_ID,
    COGNITO_REGION:         COGNITO_REGION,
    COGNITO_APP_CLIENT_ID:  COGNITO_APP_CLIENT_ID,
    // RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET, ALLOWED_ORIGIN —
    // set these manually in the Lambda console or via SSM/Secrets Manager
    // after deployment.  Do NOT hard-code secrets here.
  },
});

// Grant DynamoDB access
plansTable.grantReadData(createOrderFunction);       // reads plans
paymentsTable.grantReadWriteData(createOrderFunction); // writes pending payments

// ─────────────────────────────────────────────────────────────────────────────
// 4. API Gateway — single RestApi, shared by all routes
// ─────────────────────────────────────────────────────────────────────────────
const api = new RestApi(stack, "SignupApi", {
  // CORS at the API level — applies to every resource that opts in via
  // addCorsPreflight() below.  Tighten allowOrigins in production.
  defaultCorsPreflightOptions: {
    allowOrigins: Cors.ALL_ORIGINS,
    allowMethods: ["POST", "GET", "OPTIONS"],
    allowHeaders: [
      "Content-Type",
      "Authorization",
      "X-Amz-Date",
      "X-Api-Key",
      "X-Amz-Security-Token",
    ],
    maxAge: Duration.minutes(10),
  },
});

// ── /signup (pre-existing) ────────────────────────────────────────────────
const signupResource = api.root.addResource("signup");
signupResource.addMethod(
  "POST",
  new LambdaIntegration(zapporaFunction),
  { authorizationType: AuthorizationType.NONE }
);

// ── /payments ─────────────────────────────────────────────────────────────
const paymentsResource = api.root.addResource("payments");

// ── /payments/create-order ────────────────────────────────────────────────
const createOrderResource = paymentsResource.addResource("create-order");
createOrderResource.addMethod(
  "POST",
  new LambdaIntegration(createOrderFunction, {
    // Payload format: API GW REST uses proxy integration by default.
    // The Lambda reads event.headers, event.body, event.requestContext.
    proxy: true,
  }),
  {
    // Authorization is handled inside the Lambda (JWT validation).
    // Setting NONE here means API Gateway forwards ALL requests including
    // those with missing/invalid tokens — the Lambda returns 401 itself.
    authorizationType: AuthorizationType.NONE,
  }
);

// ─────────────────────────────────────────────────────────────────────────────
// 5. Lambda resource policy — grant API Gateway permission to invoke
//
//    This is the fix for the core bug:
//    WITHOUT this, API Gateway cannot invoke the Lambda and returns HTTP 500
//    with zero CloudWatch logs from the Lambda side.
// ─────────────────────────────────────────────────────────────────────────────
createOrderFunction.addPermission("ApiGatewayInvokePermission", {
  principal: new ServicePrincipal("apigateway.amazonaws.com"),
  // Restrict to the exact route to follow least-privilege.
  // sourceArn format: arn:aws:execute-api:<region>:<account>:<api-id>/<stage>/POST/payments/create-order
  sourceArn: api.arnForExecuteApi("POST", "/payments/create-order", "*"),
});

// Grant the existing zappora function permission too (defensive — keeps /signup working)
zapporaFunction.addPermission("ApiGatewayInvokePermissionSignup", {
  principal: new ServicePrincipal("apigateway.amazonaws.com"),
  sourceArn: api.arnForExecuteApi("POST", "/signup", "*"),
});

// ─────────────────────────────────────────────────────────────────────────────
// 6. Outputs
// ─────────────────────────────────────────────────────────────────────────────
backend.addOutput({
  custom: {
    signupUrl:       `${api.url}signup`,
    createOrderUrl:  `${api.url}payments/create-order`,
    plansTableName:  plansTable.tableName,
    paymentsTableName: paymentsTable.tableName,
  },
});

// Also emit as CloudFormation outputs for visibility in the AWS console
new CfnOutput(stack, "CreateOrderEndpoint", {
  value: `${api.url}payments/create-order`,
  description: "POST endpoint for Razorpay order creation",
});
new CfnOutput(stack, "PlansTableName", {
  value: plansTable.tableName,
  description: "DynamoDB table for plan catalog",
});
new CfnOutput(stack, "PaymentsTableName", {
  value: paymentsTable.tableName,
  description: "DynamoDB table for payment records",
});
