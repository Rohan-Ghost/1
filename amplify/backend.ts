import { defineBackend } from "@aws-amplify/backend";
import { Duration, RemovalPolicy } from "aws-cdk-lib";
import {
  Table,
  AttributeType,
  BillingMode,
  ProjectionType,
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
} from "aws-cdk-lib/aws-apigateway";
import {
  StateMachine,
  DefinitionBody,
  Pass,
} from "aws-cdk-lib/aws-stepfunctions";
import { Effect, PolicyStatement } from "aws-cdk-lib/aws-iam";

export const backend = defineBackend({});

const stack = backend.createStack("zappora-production");

const cognitoUserPoolId = process.env.COGNITO_USER_POOL_ID ?? "us-east-1_QV5rdAsN8";
const cognitoRegion = process.env.COGNITO_REGION ?? "us-east-1";
const cognitoAppClientId = process.env.COGNITO_APP_CLIENT_ID ?? "3g82kingkpkr5r3tiavl3ar6p6";
const allowedOrigin = process.env.ALLOWED_ORIGIN ?? "https://zappora.co";
const amplifyAppId = process.env.AMPLIFY_APP_ID ?? "d20kfrefzf4l9a";
const cloudFrontIds = process.env.CLOUDFRONT_DISTRIBUTION_IDS ?? "E3QNG00FON1BAQ,ER5V9LFDEN3K4";
const route53ZoneId = process.env.ROUTE53_HOSTED_ZONE_ID ?? "Z03371671AGZU0W8II65W";

const earlyAccessTable = new Table(stack, "EarlyAccess", {
  tableName: "zappora-early-access",
  partitionKey: { name: "email", type: AttributeType.STRING },
  billingMode: BillingMode.PAY_PER_REQUEST,
  removalPolicy: RemovalPolicy.RETAIN,
});

const deploymentsTable = new Table(stack, "Deployments", {
  tableName: "zappora-deployments",
  partitionKey: { name: "deployment_id", type: AttributeType.STRING },
  billingMode: BillingMode.PAY_PER_REQUEST,
  removalPolicy: RemovalPolicy.RETAIN,
});

const onboardingTable = new Table(stack, "Onboarding", {
  tableName: "zappora-onboarding",
  partitionKey: { name: "workspace_id", type: AttributeType.STRING },
  billingMode: BillingMode.PAY_PER_REQUEST,
  removalPolicy: RemovalPolicy.RETAIN,
});

const plansTable = new Table(stack, "Plans", {
  tableName: "zappora-plans",
  partitionKey: { name: "plan_id", type: AttributeType.STRING },
  billingMode: BillingMode.PAY_PER_REQUEST,
  removalPolicy: RemovalPolicy.RETAIN,
});

const paymentsTable = new Table(stack, "Payments", {
  tableName: "zappora-payments",
  partitionKey: { name: "payment_id", type: AttributeType.STRING },
  billingMode: BillingMode.PAY_PER_REQUEST,
  removalPolicy: RemovalPolicy.RETAIN,
});

paymentsTable.addGlobalSecondaryIndex({
  indexName: "razorpay_order_id-index",
  partitionKey: { name: "razorpay_order_id", type: AttributeType.STRING },
  projectionType: ProjectionType.ALL,
});

paymentsTable.addGlobalSecondaryIndex({
  indexName: "razorpay_payment_id-index",
  partitionKey: { name: "razorpay_payment_id", type: AttributeType.STRING },
  projectionType: ProjectionType.ALL,
});

const productionDeploymentStateMachine = new StateMachine(stack, "ProductionDeploymentSF", {
  stateMachineName: "sf2-production-deployment",
  definitionBody: DefinitionBody.fromChainable(
    new Pass(stack, "AcknowledgePaymentAndDeploy", {
      comment: "Production deployment orchestration entry — extend with Amplify, CloudFront, Route53 tasks",
      result: {
        value: {
          status: "accepted",
          message: "sf2-production-deployment execution started",
        },
      },
      resultPath: "$.deploymentAck",
    }),
  ),
  timeout: Duration.hours(2),
});

const apiFunction = new Function(stack, "ZapporaApiFunction", {
  runtime: Runtime.PYTHON_3_10,
  handler: "index.handler",
  code: Code.fromAsset("zappora-backend/package"),
  timeout: Duration.seconds(30),
  memorySize: 512,
  environment: {
    TABLE_NAME: earlyAccessTable.tableName,
    DEPLOYMENTS_TABLE: deploymentsTable.tableName,
    ONBOARDING_TABLE: onboardingTable.tableName,
    PLANS_TABLE: plansTable.tableName,
    PAYMENTS_TABLE: paymentsTable.tableName,
    COGNITO_USER_POOL_ID: cognitoUserPoolId,
    COGNITO_REGION: cognitoRegion,
    COGNITO_APP_CLIENT_ID: cognitoAppClientId,
    ALLOWED_ORIGIN: allowedOrigin,
    PRODUCTION_STATE_MACHINE_ARN: productionDeploymentStateMachine.stateMachineArn,
    PRODUCTION_STATE_MACHINE_NAME: productionDeploymentStateMachine.stateMachineName,
    AMPLIFY_APP_ID: amplifyAppId,
    CLOUDFRONT_DISTRIBUTION_IDS: cloudFrontIds,
    ROUTE53_HOSTED_ZONE_ID: route53ZoneId,
    RAZORPAY_KEY_ID: process.env.RAZORPAY_KEY_ID ?? "",
    RAZORPAY_KEY_SECRET: process.env.RAZORPAY_KEY_SECRET ?? "",
    RAZORPAY_WEBHOOK_SECRET: process.env.RAZORPAY_WEBHOOK_SECRET ?? process.env.RAZORPAY_KEY_SECRET ?? "",
  },
});

earlyAccessTable.grantReadWriteData(apiFunction);
deploymentsTable.grantReadWriteData(apiFunction);
onboardingTable.grantReadWriteData(apiFunction);
plansTable.grantReadData(apiFunction);
paymentsTable.grantReadWriteData(apiFunction);

apiFunction.addToRolePolicy(
  new PolicyStatement({
    effect: Effect.ALLOW,
    actions: ["states:StartExecution", "states:DescribeExecution"],
    resources: [
      productionDeploymentStateMachine.stateMachineArn,
      `${productionDeploymentStateMachine.stateMachineArn.replace(":stateMachine:", ":execution:")}:*`,
    ],
  }),
);

const api = new RestApi(stack, "RazorpayWebhookApi", {
  restApiName: "Razorpay-Webhook-API",
  defaultCorsPreflightOptions: {
    allowOrigins: Cors.ALL_ORIGINS,
    allowMethods: Cors.ALL_METHODS,
    allowHeaders: ["Content-Type", "Authorization", "X-Razorpay-Signature"],
  },
});

const integration = new LambdaIntegration(apiFunction);

api.root.addResource("signup").addMethod("POST", integration);

const payments = api.root.addResource("payments");
payments.addResource("create-order").addMethod("POST", integration);
payments.addResource("verify").addMethod("POST", integration);

const webhooks = api.root.addResource("webhooks");
webhooks.addResource("razorpay").addMethod("POST", integration);

const apiV1 = api.root.addResource("api").addResource("v1");
apiV1.addResource("onboarding").addMethod("POST", integration);

const billing = apiV1.addResource("billing");
billing.addResource("trial").addMethod("POST", integration);
billing.addResource("contact-sales").addMethod("POST", integration);

const domains = apiV1.addResource("domains");
domains.addResource("validate").addMethod("POST", integration);

const deploy = apiV1.addResource("deploy");
deploy.addMethod("POST", integration);
deploy.addResource("{deploymentId}").addMethod("GET", integration);

backend.addOutput({
  custom: {
    apiUrl: api.url,
    apiId: api.restApiId,
    signupUrl: `${api.url}signup`,
    deployApiUrl: `${api.url}api/v1`,
    paymentsUrl: `${api.url}payments/create-order`,
    webhookUrl: `${api.url}webhooks/razorpay`,
    productionStateMachineArn: productionDeploymentStateMachine.stateMachineArn,
    plansTable: plansTable.tableName,
    paymentsTable: paymentsTable.tableName,
    deploymentsTable: deploymentsTable.tableName,
  },
});
