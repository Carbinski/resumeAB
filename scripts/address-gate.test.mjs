import assert from "node:assert/strict";
import { once } from "node:events";
import http from "node:http";
import { describe, test } from "node:test";

import {
  createAddressGate,
  forwardHeaders,
  isLoopbackPeer,
  pinForwardedFor,
} from "./address-gate.mjs";

describe("pinForwardedFor", () => {
  test("a loopback peer keeps only the last forwarded address", () => {
    assert.equal(pinForwardedFor("127.0.0.1", null), null);
    assert.equal(pinForwardedFor("::1", "203.0.113.9"), "203.0.113.9");
    assert.equal(pinForwardedFor("127.0.0.2", "8.8.8.8, 203.0.113.9"), "203.0.113.9");
    assert.equal(pinForwardedFor("::ffff:127.0.0.1", " 198.51.100.4 "), "198.51.100.4");
    assert.equal(isLoopbackPeer("0:0:0:0:0:0:0:1"), true);
  });

  test("an empty or invalid last entry does not fall back to a client-supplied address", () => {
    assert.equal(pinForwardedFor("127.0.0.1", "203.0.113.9, "), "");
    assert.equal(pinForwardedFor("127.0.0.1", "203.0.113.9, not-an-ip"), "");
    assert.equal(pinForwardedFor("::1", ["203.0.113.9", ""]), "");
  });

  test("a direct peer replaces a forged forwarded list with the socket address", () => {
    assert.equal(pinForwardedFor("198.51.100.4", "1.1.1.1, 203.0.113.9"), "198.51.100.4");
    assert.equal(pinForwardedFor("::ffff:203.0.113.50", "8.8.8.8"), "203.0.113.50");
    assert.equal(pinForwardedFor("2001:db8::9", "203.0.113.9"), "2001:db8::9");
    assert.equal(pinForwardedFor("not-a-peer", "203.0.113.9"), "");
    assert.equal(isLoopbackPeer("203.0.113.9"), false);
    assert.equal(isLoopbackPeer("10.0.0.1"), false);
  });
});

describe("forwardHeaders", () => {
  test("drops hop-by-hop headers and a client-supplied ladder address", () => {
    const headers = forwardHeaders(
      {
        host: "ladder.example.com",
        connection: "close",
        "x-forwarded-for": "1.1.1.1, 203.0.113.9",
        "x-forwarded-proto": "https",
        "x-ladder-client-ip": "198.51.100.20",
        "content-type": "application/json",
      },
      "127.0.0.1",
    );
    assert.equal(headers.host, "ladder.example.com");
    assert.equal(headers["x-forwarded-proto"], "https");
    assert.equal(headers["content-type"], "application/json");
    assert.equal(headers["x-forwarded-for"], "203.0.113.9");
    assert.equal(headers.connection, undefined);
    assert.equal(headers["x-ladder-client-ip"], undefined);
  });
});

function listen(server) {
  server.listen(0, "127.0.0.1");
  return once(server, "listening").then(() => server.address().port);
}

function request({ port, path = "/", method = "GET", headers = {}, body }) {
  return new Promise((resolve, reject) => {
    const req = http.request(
      { hostname: "127.0.0.1", port, path, method, headers },
      (res) => {
        const chunks = [];
        res.on("data", (chunk) => chunks.push(chunk));
        res.on("end", () => {
          resolve({
            status: res.statusCode,
            headers: res.headers,
            body: Buffer.concat(chunks).toString("utf8"),
          });
        });
      },
    );
    req.on("error", reject);
    if (body) req.end(body);
    else req.end();
  });
}

describe("createAddressGate", () => {
  test("a loopback proxy address and the request body reach Next.js", async () => {
    const seen = [];
    const upstream = http.createServer((req, res) => {
      const chunks = [];
      req.on("data", (chunk) => chunks.push(chunk));
      req.on("end", () => {
        seen.push({
          forwarded: req.headers["x-forwarded-for"] ?? null,
          host: req.headers.host,
          ladder: req.headers["x-ladder-client-ip"] ?? null,
          body: Buffer.concat(chunks).toString("utf8"),
        });
        res.writeHead(200, {
          "content-type": "text/plain; charset=utf-8",
          "set-cookie": ["ladder_session=one; Path=/", "ladder_session=two; Path=/"],
          connection: "close",
        });
        res.end("ok");
      });
    });
    const upstreamPort = await listen(upstream);
    const gate = createAddressGate({ upstreamHost: "127.0.0.1", upstreamPort });
    const port = await listen(gate);
    try {
      const sent = await request({
        port,
        method: "POST",
        path: "/api/ladder/auth/login",
        headers: {
          host: "ladder.example.com",
          "content-type": "application/json",
          "x-forwarded-for": "8.8.8.8, 203.0.113.9",
          "x-ladder-client-ip": "198.51.100.20",
        },
        body: '{"email":"ada@example.test"}',
      });
      assert.equal(sent.status, 200);
      assert.equal(sent.body, "ok");
      assert.deepEqual(sent.headers["set-cookie"], [
        "ladder_session=one; Path=/",
        "ladder_session=two; Path=/",
      ]);
      assert.deepEqual(seen, [
        {
          forwarded: "203.0.113.9",
          host: "ladder.example.com",
          ladder: null,
          body: '{"email":"ada@example.test"}',
        },
      ]);

      seen.length = 0;
      await request({ port, path: "/health" });
      assert.equal(seen[0].forwarded, null);
    } finally {
      gate.closeAllConnections();
      upstream.closeAllConnections();
      await Promise.all([once(gate.close(), "close"), once(upstream.close(), "close")]);
    }
  });

  test("an unreachable site answers 502", async () => {
    const reserved = http.createServer();
    const closedPort = await listen(reserved);
    reserved.closeAllConnections();
    await once(reserved.close(), "close");
    const gate = createAddressGate({ upstreamHost: "127.0.0.1", upstreamPort: closedPort });
    const port = await listen(gate);
    try {
      const response = await request({ port, path: "/" });
      assert.equal(response.status, 502);
      assert.equal(response.body, "The site is not running.");
    } finally {
      gate.closeAllConnections();
      await once(gate.close(), "close");
    }
  });
});
