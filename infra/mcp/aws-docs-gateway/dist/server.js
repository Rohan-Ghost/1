"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
const node_crypto_1 = require("node:crypto");
const express_js_1 = require("@modelcontextprotocol/sdk/server/express.js");
const streamableHttp_js_1 = require("@modelcontextprotocol/sdk/server/streamableHttp.js");
const types_js_1 = require("@modelcontextprotocol/sdk/types.js");
const dotenv_1 = __importDefault(require("dotenv"));
const aws_docs_proxy_js_1 = require("./aws-docs-proxy.js");
dotenv_1.default.config();
const PORT = Number(process.env.PORT) || 8000;
const allowedHosts = (process.env.ALLOWED_HOSTS ?? "localhost,127.0.0.1")
    .split(",")
    .map((host) => host.trim())
    .filter(Boolean);
const app = (0, express_js_1.createMcpExpressApp)({
    host: "0.0.0.0",
    allowedHosts,
});
const transports = {};
app.get("/health", (_req, res) => {
    res.status(200).json({
        status: "healthy",
        service: "aws-docs-mcp-gateway",
        transport: "streamable-http",
    });
});
const mcpPostHandler = async (req, res) => {
    const sessionIdHeader = req.headers["mcp-session-id"];
    const sessionId = Array.isArray(sessionIdHeader)
        ? sessionIdHeader[0]
        : sessionIdHeader;
    try {
        let transport;
        if (sessionId && transports[sessionId]) {
            transport = transports[sessionId];
        }
        else if (sessionId && !transports[sessionId]) {
            res.status(404).json({
                jsonrpc: "2.0",
                error: { code: -32001, message: "Session not found" },
                id: null,
            });
            return;
        }
        else if (!sessionId && (0, types_js_1.isInitializeRequest)(req.body)) {
            transport = new streamableHttp_js_1.StreamableHTTPServerTransport({
                sessionIdGenerator: () => (0, node_crypto_1.randomUUID)(),
                onsessioninitialized: (id) => {
                    transports[id] = transport;
                },
            });
            transport.onclose = () => {
                const sid = transport?.sessionId;
                if (sid && transports[sid]) {
                    delete transports[sid];
                }
            };
            const server = await (0, aws_docs_proxy_js_1.createAwsDocsServer)();
            await server.connect(transport);
            await transport.handleRequest(req, res, req.body);
            return;
        }
        else {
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
    }
    catch (error) {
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
const mcpSessionHandler = async (req, res) => {
    const sessionIdHeader = req.headers["mcp-session-id"];
    const sessionId = Array.isArray(sessionIdHeader)
        ? sessionIdHeader[0]
        : sessionIdHeader;
    if (!sessionId) {
        res.status(400).send("Missing session ID");
        return;
    }
    if (!transports[sessionId]) {
        res.status(404).send("Session not found");
        return;
    }
    await transports[sessionId].handleRequest(req, res);
};
app.post("/mcp", mcpPostHandler);
app.get("/mcp", mcpSessionHandler);
app.delete("/mcp", mcpSessionHandler);
const server = app.listen(PORT, "0.0.0.0", () => {
    console.log(`AWS Docs MCP gateway listening on 0.0.0.0:${PORT}`);
});
async function shutdown(signal) {
    console.log(`${signal} received. Shutting down...`);
    for (const sessionId of Object.keys(transports)) {
        try {
            await transports[sessionId].close();
            delete transports[sessionId];
        }
        catch (error) {
            console.error(`Failed to close transport ${sessionId}:`, error);
        }
    }
    server.close(() => process.exit(0));
}
process.on("SIGINT", () => void shutdown("SIGINT"));
process.on("SIGTERM", () => void shutdown("SIGTERM"));
