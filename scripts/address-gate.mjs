// Sits in front of `next start`. Next.js copies the last X-Forwarded-For entry
// into the address the API rate-limits, and it only fills that header from the
// socket when the header is missing. A client who can open this port would
// otherwise choose the entry. Loopback is the one local HTTPS proxy, which
// already wrote the visitor address; any other peer replaces the header.

import http from "node:http";
import { BlockList, isIP } from "node:net";
import { pathToFileURL } from "node:url";

const HOP_BY_HOP = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
]);

const LOOPBACK = new BlockList();
LOOPBACK.addSubnet("127.0.0.0", 8, "ipv4");
LOOPBACK.addAddress("::1", "ipv6");

/** IP from a socket or a forwarded entry, or null when it is not an IP. */
export function normalizePeer(address) {
  if (typeof address !== "string") return null;
  let host = address.trim();
  if (host.startsWith("[") && host.endsWith("]")) host = host.slice(1, -1);
  const zone = host.indexOf("%");
  if (zone !== -1) host = host.slice(0, zone);
  const mapped = host.toLowerCase().startsWith("::ffff:") ? host.slice("::ffff:".length) : null;
  if (mapped && isIP(mapped) === 4) return mapped;
  if (isIP(host) === 0) return null;
  return host;
}

export function isLoopbackPeer(address) {
  const host = normalizePeer(address);
  if (!host) return false;
  const family = isIP(host) === 4 ? "ipv4" : "ipv6";
  return LOOPBACK.check(host, family);
}

/**
 * Header value to send upstream.
 * Null leaves the header unset. A string replaces it.
 * The last entry is the only one the site reads, and an empty last entry
 * must not fall back to an earlier value the client supplied.
 */
export function pinForwardedFor(peer, header) {
  if (isLoopbackPeer(peer)) {
    if (header == null) return null;
    return lastForwardedAddress(header);
  }
  return normalizePeer(peer) ?? "";
}

function lastForwardedAddress(header) {
  const joined = Array.isArray(header) ? header.join(", ") : String(header);
  const last = joined.split(",").at(-1)?.trim() ?? "";
  if (!last) return "";
  return normalizePeer(last) ?? "";
}

export function forwardHeaders(headers, peer) {
  const out = {};
  for (const [name, value] of Object.entries(headers)) {
    if (HOP_BY_HOP.has(name) || name === "x-ladder-client-ip") continue;
    out[name] = value;
  }
  const pinned = pinForwardedFor(peer, headers["x-forwarded-for"]);
  if (pinned === null) delete out["x-forwarded-for"];
  else out["x-forwarded-for"] = pinned;
  return out;
}

function responseHeaders(headers) {
  const out = {};
  for (const [name, value] of Object.entries(headers)) {
    if (HOP_BY_HOP.has(name)) continue;
    out[name] = value;
  }
  return out;
}

function fail(res) {
  if (res.headersSent || res.destroyed || res.writableEnded) {
    res.destroy();
    return;
  }
  res.writeHead(502, {
    "content-type": "text/plain; charset=utf-8",
    "cache-control": "no-store",
    connection: "close",
  });
  res.end("The site is not running.");
}

export function createAddressGate({ upstreamHost, upstreamPort }) {
  const server = http.createServer((req, res) => {
    if (!req.url?.startsWith("/")) {
      res.writeHead(400, {
        "content-type": "text/plain; charset=utf-8",
        "cache-control": "no-store",
        connection: "close",
      });
      res.end("Bad request.");
      return;
    }
    const proxyReq = http.request(
      {
        hostname: upstreamHost,
        port: upstreamPort,
        method: req.method,
        path: req.url,
        headers: forwardHeaders(req.headers, req.socket.remoteAddress),
      },
      (proxyRes) => {
        res.writeHead(proxyRes.statusCode ?? 502, responseHeaders(proxyRes.headers));
        proxyRes.on("error", () => fail(res));
        proxyRes.pipe(res);
      },
    );
    proxyReq.on("error", () => fail(res));
    req.on("error", () => proxyReq.destroy());
    req.on("aborted", () => proxyReq.destroy());
    res.on("close", () => {
      if (!res.writableEnded) proxyReq.destroy();
    });
    req.pipe(proxyReq);
  });
  // Node's socket timeout would cut a lab comparison that sits quiet while the
  // judge runs. Header and request-body timeouts stay at Node's defaults.
  server.timeout = 0;
  return server;
}

function parsePort(value, name) {
  if (!/^[0-9]+$/.test(value)) {
    console.error(`${name} must be a number.`);
    process.exit(1);
  }
  const port = Number(value);
  if (port > 65535) {
    console.error(`${name} must be a number.`);
    process.exit(1);
  }
  return port;
}

function listenFromEnv() {
  const port = parsePort(process.env.PORT ?? "3000", "PORT");
  const upstreamPort = parsePort(process.env.LADDER_NEXT_PORT ?? "3001", "LADDER_NEXT_PORT");
  const host = process.env.LADDER_WEB_HOST ?? "127.0.0.1";
  const upstreamHost = process.env.LADDER_NEXT_HOST ?? "127.0.0.1";
  if (!isLoopbackPeer(upstreamHost)) {
    console.error("LADDER_NEXT_HOST must be a loopback address.");
    process.exit(1);
  }
  if (port === upstreamPort && host === upstreamHost) {
    console.error("LADDER_NEXT_PORT must be different from PORT.");
    process.exit(1);
  }
  const server = createAddressGate({ upstreamHost, upstreamPort });
  server.on("error", (error) => {
    console.error(error.message);
    process.exit(1);
  });
  server.listen(port, host, () => {
    const bound = server.address();
    const actual = bound && typeof bound === "object" ? bound.port : port;
    console.log(`Address gate listening on http://${host}:${actual}`);
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  listenFromEnv();
}
