"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.requireApiKey = requireApiKey;
function requireApiKey(req, res, next) {
    const expected = process.env.MCP_API_KEY;
    if (!expected) {
        res.status(500).json({ error: "MCP_API_KEY is not configured" });
        return;
    }
    const header = req.headers.authorization;
    if (!header?.startsWith("Bearer ")) {
        res.status(401).json({ error: "Missing or invalid Authorization header" });
        return;
    }
    const token = header.slice("Bearer ".length).trim();
    if (token !== expected) {
        res.status(403).json({ error: "Invalid API key" });
        return;
    }
    next();
}
