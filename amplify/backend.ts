import { defineBackend } from "@aws-amplify/backend";
import { Stack } from "aws-cdk-lib";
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
} from "aws-cdk-lib/aws-apigateway";

export const backend = defineBackend({});

const stack = backend.createStack("zappora-stack");

//
// 🔹 1. DynamoDB → earlyaccess
//
const earlyAccessTable = new Table(stack, "EarlyAccess", {
  partitionKey: { name: "email", type: AttributeType.STRING },
  billingMode: BillingMode.PAY_PER_REQUEST,
});

//
// 🔹 2. Lambda → zappora
//
const zapporaFunction = new Function(stack, "ZapporaFunction", {
  runtime: Runtime.PYTHON_3_10,
  handler: "index.handler",
  code: Code.fromAsset("zappora-backend"), // adjust if needed
  environment: {
    TABLE_NAME: earlyAccessTable.tableName,
  },
});

earlyAccessTable.grantReadWriteData(zapporaFunction);

//
// 🔹 3. API Gateway → signupapi
//
const api = new RestApi(stack, "SignupApi");

const signupResource = api.root.addResource("signup");

signupResource.addMethod(
  "POST",
  new LambdaIntegration(zapporaFunction)
);

//
// 🔹 4. Outputs (for frontend)
//
backend.addOutput({
  custom: {
    signupUrl: `${api.url}signup`,
  },
});