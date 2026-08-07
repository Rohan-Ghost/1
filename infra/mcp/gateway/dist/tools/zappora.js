"use strict";
var __createBinding = (this && this.__createBinding) || (Object.create ? (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    var desc = Object.getOwnPropertyDescriptor(m, k);
    if (!desc || ("get" in desc ? !m.__esModule : desc.writable || desc.configurable)) {
      desc = { enumerable: true, get: function() { return m[k]; } };
    }
    Object.defineProperty(o, k2, desc);
}) : (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    o[k2] = m[k];
}));
var __setModuleDefault = (this && this.__setModuleDefault) || (Object.create ? (function(o, v) {
    Object.defineProperty(o, "default", { enumerable: true, value: v });
}) : function(o, v) {
    o["default"] = v;
});
var __importStar = (this && this.__importStar) || (function () {
    var ownKeys = function(o) {
        ownKeys = Object.getOwnPropertyNames || function (o) {
            var ar = [];
            for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k)) ar[ar.length] = k;
            return ar;
        };
        return ownKeys(o);
    };
    return function (mod) {
        if (mod && mod.__esModule) return mod;
        var result = {};
        if (mod != null) for (var k = ownKeys(mod), i = 0; i < k.length; i++) if (k[i] !== "default") __createBinding(result, mod, k[i]);
        __setModuleDefault(result, mod);
        return result;
    };
})();
Object.defineProperty(exports, "__esModule", { value: true });
exports.createZapporaServer = createZapporaServer;
const mcp_js_1 = require("@modelcontextprotocol/sdk/server/mcp.js");
const z = __importStar(require("zod"));
const API_BASE = process.env.ZAPPORA_API_BASE_URL ??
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
async function fetchJson(url) {
    const response = await fetch(url, {
        headers: { Accept: "application/json" },
        signal: AbortSignal.timeout(15_000),
    });
    const text = await response.text();
    let body = text;
    try {
        body = JSON.parse(text);
    }
    catch {
        // keep raw text
    }
    return {
        status: response.status,
        ok: response.ok,
        body,
    };
}
function createZapporaServer() {
    const server = new mcp_js_1.McpServer({
        name: "zappora-mcp",
        version: "1.0.0",
    }, { capabilities: { logging: {} } });
    server.registerTool("server_info", {
        description: "Return MCP gateway host and environment metadata",
        inputSchema: {},
    }, async () => ({
        content: [
            {
                type: "text",
                text: JSON.stringify({
                    service: "zappora-mcp-gateway",
                    region: PRODUCTION_CONFIG.region,
                    nodeEnv: process.env.NODE_ENV ?? "production",
                    timestamp: new Date().toISOString(),
                }, null, 2),
            },
        ],
    }));
    server.registerTool("zappora_get_config", {
        description: "Return Zappora production AWS resource configuration summary",
        inputSchema: {},
    }, async () => ({
        content: [
            {
                type: "text",
                text: JSON.stringify(PRODUCTION_CONFIG, null, 2),
            },
        ],
    }));
    server.registerTool("zappora_api_health", {
        description: "Check reachability of the Zappora HTTP API base URL",
        inputSchema: {},
    }, async () => {
        const result = await fetchJson(API_BASE);
        return {
            content: [
                {
                    type: "text",
                    text: JSON.stringify({ url: API_BASE, result }, null, 2),
                },
            ],
        };
    });
    server.registerTool("zappora_api_get", {
        description: "Perform a GET request against the Zappora HTTP API",
        inputSchema: {
            path: z
                .string()
                .describe("API path, e.g. /prod/plans or /plans"),
        },
    }, async ({ path }) => {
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
    });
    server.registerResource("zappora-config", "zappora://config/production", { mimeType: "application/json" }, async () => ({
        contents: [
            {
                uri: "zappora://config/production",
                mimeType: "application/json",
                text: JSON.stringify(PRODUCTION_CONFIG, null, 2),
            },
        ],
    }));
    return server;
}
