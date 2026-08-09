"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.createAwsDocsServer = createAwsDocsServer;
const index_js_1 = require("@modelcontextprotocol/sdk/client/index.js");
const stdio_js_1 = require("@modelcontextprotocol/sdk/client/stdio.js");
const index_js_2 = require("@modelcontextprotocol/sdk/server/index.js");
const types_js_1 = require("@modelcontextprotocol/sdk/types.js");
function envRecord() {
    return Object.fromEntries(Object.entries(process.env).filter((entry) => entry[1] !== undefined));
}
async function createAwsDocsServer() {
    const clientTransport = new stdio_js_1.StdioClientTransport({
        command: "uvx",
        args: ["awslabs.aws-documentation-mcp-server@latest"],
        env: {
            ...envRecord(),
            FASTMCP_LOG_LEVEL: process.env.FASTMCP_LOG_LEVEL ?? "ERROR",
            AWS_DOCUMENTATION_PARTITION: process.env.AWS_DOCUMENTATION_PARTITION ?? "aws",
        },
    });
    const client = new index_js_1.Client({ name: "aws-docs-gateway", version: "1.0.0" }, { capabilities: {} });
    await client.connect(clientTransport);
    const server = new index_js_2.Server({ name: "awslabs.aws-documentation-mcp-server", version: "1.0.0" }, { capabilities: { tools: { listChanged: false } } });
    server.setRequestHandler(types_js_1.ListToolsRequestSchema, async () => client.listTools());
    server.setRequestHandler(types_js_1.CallToolRequestSchema, async (request) => client.callTool(request.params));
    return server;
}
