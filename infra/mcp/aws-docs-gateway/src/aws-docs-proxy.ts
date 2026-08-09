import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";
import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
} from "@modelcontextprotocol/sdk/types.js";

function envRecord(): Record<string, string> {
  return Object.fromEntries(
    Object.entries(process.env).filter(
      (entry): entry is [string, string] => entry[1] !== undefined
    )
  );
}

export async function createAwsDocsServer(): Promise<Server> {
  const clientTransport = new StdioClientTransport({
    command: "uvx",
    args: ["awslabs.aws-documentation-mcp-server@latest"],
    env: {
      ...envRecord(),
      FASTMCP_LOG_LEVEL: process.env.FASTMCP_LOG_LEVEL ?? "ERROR",
      AWS_DOCUMENTATION_PARTITION:
        process.env.AWS_DOCUMENTATION_PARTITION ?? "aws",
    },
  });

  const client = new Client(
    { name: "aws-docs-gateway", version: "1.0.0" },
    { capabilities: {} }
  );
  await client.connect(clientTransport);

  const server = new Server(
    { name: "awslabs.aws-documentation-mcp-server", version: "1.0.0" },
    { capabilities: { tools: { listChanged: false } } }
  );

  server.setRequestHandler(ListToolsRequestSchema, async () =>
    client.listTools()
  );

  server.setRequestHandler(CallToolRequestSchema, async (request) =>
    client.callTool(request.params)
  );

  return server;
}
