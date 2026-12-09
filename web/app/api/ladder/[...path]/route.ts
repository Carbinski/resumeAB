import { type NextRequest } from "next/server";
import { MAX_UPLOAD_BYTES as MAX_FILE_BYTES, TOO_BIG_MESSAGE } from "@/lib/brand";
import { logAccess, publicApiPath } from "@/lib/accessLog";

const ORIGIN = process.env.LADDER_API_ORIGIN ?? "http://127.0.0.1:8000";
const SESSION_COOKIE = "ladder_session";
const PATH_SEGMENT = /^[A-Za-z0-9._-]+$/;
// The résumé cap plus multipart framing and form fields, as in resume_ab/api.py.
// Everything else is a small JSON body.
const MAX_UPLOAD_BYTES = MAX_FILE_BYTES + 1024 * 1024;
const MAX_JSON_BYTES = 256 * 1024;
// A lab comparison waits on two judge calls, each with its own retries.
const UPSTREAM_TIMEOUT_MS = 180_000;
const CLIENT_IP_HEADER = "x-ladder-client-ip";

function requestIsSecure(request: NextRequest): boolean {
  if (request.nextUrl.protocol === "https:") return true;
  const forwarded = request.headers.get("x-forwarded-proto");
  return forwarded?.split(",")[0]?.trim() === "https";
}

function hardenSetCookie(header: string, secure: boolean): string | null {
  const segments = header
    .split(";")
    .map((part) => part.trim())
    .filter(Boolean);
  if (segments.length === 0) return null;
  const pair = segments[0];
  const eq = pair.indexOf("=");
  if (eq <= 0) return null;
  const name = pair.slice(0, eq).trim();
  if (name !== SESSION_COOKIE) return null;
  const extras = segments.slice(1).filter((attr) => {
    const key = attr.split("=")[0]?.trim().toLowerCase();
    return key === "max-age" || key === "expires";
  });
  const parts = [pair, "Path=/", "HttpOnly", "SameSite=Lax", ...extras];
  if (secure) parts.push("Secure");
  return parts.join("; ");
}

/**
 * Writes must come from this site. SameSite=Lax already keeps the cookie off
 * cross-site requests; this also refuses sibling subdomains and old browsers.
 * Requests without either header (curl, server-side calls) carry no ambient
 * browser cookie to abuse, so they pass.
 */
function isCrossSiteWrite(request: NextRequest): boolean {
  if (request.method === "GET" || request.method === "HEAD") return false;
  const fetchSite = request.headers.get("sec-fetch-site");
  if (fetchSite && fetchSite !== "same-origin" && fetchSite !== "none") return true;
  const origin = request.headers.get("origin");
  if (!origin) return false;
  const host = request.headers.get("x-forwarded-host")?.split(",")[0]?.trim() || request.headers.get("host");
  try {
    return new URL(origin).host !== host;
  } catch {
    return true;
  }
}

/**
 * The address of whoever connected to the nearest hop. The address gate in
 * front of `next start` leaves this header unset when it is missing, replaces
 * it with the socket address when that socket is not loopback, and keeps the
 * last entry when the socket is the local HTTPS proxy. The API only trusts
 * the header from loopback.
 */
function clientAddress(request: NextRequest): string | null {
  const last = request.headers.get("x-forwarded-for")?.split(",").at(-1)?.trim();
  return last ? last.slice(0, 64) : null;
}

/** Reads the body up to `limit` bytes. Returns null once it is larger. */
async function readCapped(request: NextRequest, limit: number): Promise<Uint8Array | null> {
  const declared = Number(request.headers.get("content-length") ?? "0");
  if (Number.isFinite(declared) && declared > limit) return null;
  if (!request.body) return new Uint8Array(0);
  const reader = request.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    total += value.byteLength;
    if (total > limit) {
      await reader.cancel();
      return null;
    }
    chunks.push(value);
  }
  const body = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    body.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return body;
}

function reply(detail: string, status: number): Response {
  return Response.json({ detail }, { status, headers: { "cache-control": "no-store" } });
}

async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const started = Date.now();
  const { path } = await context.params;
  const response = await forward(request, path);
  logAccess(request.method, publicApiPath(path), response.status, Date.now() - started);
  return response;
}

async function forward(request: NextRequest, path: string[]): Promise<Response> {
  let origin: URL;
  try {
    origin = new URL(ORIGIN);
  } catch {
    return reply("The rating service is not running.", 503);
  }
  if (origin.protocol !== "http:" && origin.protocol !== "https:") {
    return reply("The rating service is not running.", 503);
  }
  if (path.some((segment) => !PATH_SEGMENT.test(segment))) {
    return reply("Not found.", 404);
  }
  if (isCrossSiteWrite(request)) {
    return reply("Cross-site requests are not allowed.", 403);
  }
  const prefix = origin.pathname.replace(/\/$/, "");
  const target = new URL(`${prefix}/${path.join("/")}${request.nextUrl.search}`, origin);
  if (target.origin !== origin.origin) {
    return reply("Not found.", 404);
  }

  const headers = new Headers();
  const cookie = request.headers.get("cookie");
  if (cookie) headers.set("cookie", cookie);
  const contentType = request.headers.get("content-type");
  if (contentType) headers.set("content-type", contentType);
  // Authorization stays off this hop. GET /analytics is for the API port on this machine.
  const address = clientAddress(request);
  if (address) headers.set(CLIENT_IP_HEADER, address);

  let body: Uint8Array | undefined;
  if (request.method !== "GET" && request.method !== "HEAD") {
    const upload = contentType?.toLowerCase().startsWith("multipart/form-data") ?? false;
    const read = await readCapped(request, upload ? MAX_UPLOAD_BYTES : MAX_JSON_BYTES);
    if (read === null) {
      return reply(upload ? TOO_BIG_MESSAGE : "That request is too large.", 413);
    }
    body = read;
  }

  let response: Response;
  try {
    response = await fetch(target, {
      method: request.method,
      headers,
      body: body as BodyInit | undefined,
      redirect: "manual",
      cache: "no-store",
      signal: AbortSignal.timeout(UPSTREAM_TIMEOUT_MS),
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "TimeoutError") {
      return reply("The rating service took too long. Try again.", 504);
    }
    return reply("The rating service is not running.", 503);
  }

  const outgoing = new Headers({ "cache-control": "no-store" });
  const responseType = response.headers.get("content-type");
  if (responseType) outgoing.set("content-type", responseType);
  const retryAfter = response.headers.get("retry-after");
  if (retryAfter) outgoing.set("retry-after", retryAfter);
  const secure = requestIsSecure(request);
  for (const cookieHeader of response.headers.getSetCookie()) {
    const hardened = hardenSetCookie(cookieHeader, secure);
    if (hardened) outgoing.append("set-cookie", hardened);
  }
  return new Response(await response.arrayBuffer(), { status: response.status, headers: outgoing });
}

export const GET = proxy;
export const POST = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
