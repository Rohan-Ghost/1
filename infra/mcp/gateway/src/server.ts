import { randomUUID } from "node:crypto";

import { createMcpExpressApp } from "@modelcontextprotocol/sdk/server/express.js";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { isInitializeRequest } from "@modelcontextprotocol/sdk/types.js";
import dotenv from "dotenv";

import { requireApiKey } from "./middleware/auth.js";
import { createZapporaServer } from "./tools/zappora.js";

dotenv.config();

const PORT = Number(process.env.PORT) || 3000;
const allowedHosts = (process.env.ALLOWED_HOSTS ?? "localhost,127.0.0.1")
  .split(",")
  .map((host) => host.trim())
  .filter(Boolean);

const app = createMcpExpressApp({
  host: "0.0.0.0",
  allowedHosts,
});

const transports: Record<string, StreamableHTTPServerTransport> = {};

function getServer(): McpServer {
  return createZapporaServer();
}

app.get("/health", (_req, res) => {
  res.status(200).json({
    status: "healthy",
    service: "zappora-mcp-gateway",
    transport: "streamable-http",
  });
});

const mcpAuth = requireApiKey;

const mcpPostHandler = async (
  req: Parameters<typeof mcpAuth>[0],
  res: Parameters<typeof mcpAuth>[1]
) => {
  const sessionIdHeader = req.headers["mcp-session-id"];
  const sessionId = Array.isArray(sessionIdHeader)
    ? sessionIdHeader[0]
    : sessionIdHeader;

  try {
    let transport: StreamableHTTPServerTransport | undefined;

    if (sessionId && transports[sessionId]) {
      transport = transports[sessionId];
    } else if (!sessionId && isInitializeRequest(req.body)) {
      transport = new StreamableHTTPServerTransport({
        sessionIdGenerator: () => randomUUID(),
        onsessioninitialized: (id) => {
          transports[id] = transport!;
        },
      });

      transport.onclose = () => {
        const sid = transport?.sessionId;
        if (sid && transports[sid]) {
          delete transports[sid];
        }
      };

      const server = getServer();
      await server.connect(transport);
      await transport.handleRequest(req, res, req.body);
      return;
    } else {
      res.status(400).json({
        jsonrpc: "2.0",
        error: {
          code: -32000,
          message: "Bad Request: No valid session ID provided",
        },
        id: null,
      });
      return;
    }

    await transport.handleRequest(req, res, req.body);
  } catch (error) {
    console.error("MCP POST error:", error);
    if (!res.headersSent) {
      res.status(500).json({
        jsonrpc: "2.0",
        error: {
          code: -32603,
          message: "Internal server error",
        },
        id: null,
      });
    }
  }
};

const mcpGetHandler = async (
  req: Parameters<typeof mcpAuth>[0],
  res: Parameters<typeof mcpAuth>[1]
) => {
  const sessionIdHeader = req.headers["mcp-session-id"];
  const sessionId = Array.isArray(sessionIdHeader)
    ? sessionIdHeader[0]
    : sessionIdHeader;

  if (!sessionId || !transports[sessionId]) {
    res.status(400).send("Invalid or missing session ID");
    return;
  }

  await transports[sessionId].handleRequest(req, res);
};

const mcpDeleteHandler = async (
  req: Parameters<typeof mcpAuth>[0],
  res: Parameters<typeof mcpAuth>[1]
) => {
  const sessionIdHeader = req.headers["mcp-session-id"];
  const sessionId = Array.isArray(sessionIdHeader)
    ? sessionIdHeader[0]
    : sessionIdHeader;

  if (!sessionId || !transports[sessionId]) {
    res.status(400).send("Invalid or missing session ID");
    return;
  }

  await transports[sessionId].handleRequest(req, res);
};

app.post("/mcp", mcpAuth, mcpPostHandler);
app.get("/mcp", mcpAuth, mcpGetHandler);
app.delete("/mcp", mcpAuth, mcpDeleteHandler);

const server = app.listen(PORT, "0.0.0.0", () => {
  console.log(`Zappora MCP gateway listening on 0.0.0.0:${PORT}`);
});

async function shutdown(signal: string): Promise<void> {
  console.log(`${signal} received. Shutting down...`);

  for (const sessionId of Object.keys(transports)) {
    try {
      await transports[sessionId].close();
      delete transports[sessionId];
    } catch (error) {
      console.error(`Failed to close transport ${sessionId}:`, error);
    }
  }

  server.close(() => process.exit(0));
}

process.on("SIGINT", () => void shutdown("SIGINT"));
process.on("SIGTERM", () => void shutdown("SIGTERM"));
