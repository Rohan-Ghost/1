import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import * as z from "zod";

const API_BASE =
  process.env.ZAPPORA_API_BASE_URL ??
  "https://umb7hbo965.execute-api.us-east-1.amazonaws.com";

const PRODUCTION_CONFIG = {
  region: process.env.AWS_REGION ?? "us-east-1",
  apiBaseUrl: API_BASE,
  amplifyAppId: process.env.AMPLIFY_APP_ID ?? "d20kfrefzf4l9a",
  cognitoUserPoolId: process.env.COGNITO_USER_POOL_ID ?? "us-east-1_QV5rdAsN8",
  productionUrl: process.env.ZAPPORA_PRODUCTION_URL ?? "https://zappora.co",
  stepFunctions: {
    preview: "sf1-zappora-preview-pipeline-final",
    production: "sf2-production-deployment",
  },
  dynamodb: {
    plans: "Plans",
    payments: "zappora-payments",
    deployments: "zappora-deployments",
    onboarding: "zappora-onboarding",
  },
};

async function fetchJson(url: string): Promise<unknown> {
  const response = await fetch(url, {
    headers: { Accept: "application/json" },
    signal: AbortSignal.timeout(15_000),
  });

  const text = await response.text();
  let body: unknown = text;
  try {
    body = JSON.parse(text);
  } catch {
    // keep raw text
  }

  return {
    status: response.status,
    ok: response.ok,
    body,
  };
}

export function createZapporaServer(): McpServer {
  const server = new McpServer(
    {
      name: "zappora-mcp",
      version: "1.0.0",
    },
    { capabilities: { logging: {} } }
  );

  server.registerTool(
    "server_info",
    {
      description: "Return MCP gateway host and environment metadata",
      inputSchema: {},
    },
    async () => ({
      content: [
        {
          type: "text",
          text: JSON.stringify(
            {
              service: "zappora-mcp-gateway",
              region: PRODUCTION_CONFIG.region,
              nodeEnv: process.env.NODE_ENV ?? "production",
              timestamp: new Date().toISOString(),
            },
            null,
            2
          ),
        },
      ],
    })
  );

  server.registerTool(
    "zappora_get_config",
    {
      description: "Return Zappora production AWS resource configuration summary",
      inputSchema: {},
    },
    async () => ({
      content: [
        {
          type: "text",
          text: JSON.stringify(PRODUCTION_CONFIG, null, 2),
        },
      ],
    })
  );

  server.registerTool(
    "zappora_api_health",
    {
      description: "Check reachability of the Zappora HTTP API base URL",
      inputSchema: {},
    },
    async () => {
      const result = await fetchJson(API_BASE);
      return {
        content: [
          {
            type: "text",
            text: JSON.stringify({ url: API_BASE, result }, null, 2),
          },
        ],
      };
    }
  );

  server.registerTool(
    "zappora_api_get",
    {
      description: "Perform a GET request against the Zappora HTTP API",
      inputSchema: {
        path: z
          .string()
          .describe("API path, e.g. /prod/plans or /plans"),
      },
    },
    async ({ path }) => {
      const normalized = path.startsWith("/") ? path : `/${path}`;
      const url = `${API_BASE.replace(/\/$/, "")}${normalized}`;
      const result = await fetchJson(url);
      return {
        content: [
          {
            type: "text",
            text: JSON.stringify({ url, result }, null, 2),
          },
        ],
      };
    }
  );

  server.registerResource(
    "zappora-config",
    "zappora://config/production",
    { mimeType: "application/json" },
    async () => ({
      contents: [
        {
          uri: "zappora://config/production",
          mimeType: "application/json",
          text: JSON.stringify(PRODUCTION_CONFIG, null, 2),
        },
      ],
    })
  );

  return server;
}
