import type { NextConfig } from "next";

const isProduction = process.env.NODE_ENV === "production";

// The Content-Security-Policy needs a per-request nonce, so it is set in `proxy.ts`.
const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
  ...(isProduction ? [{ key: "Strict-Transport-Security", value: "max-age=31536000" }] : []),
];

const nextConfig: NextConfig = {
  // Chrome and curl often use 127.0.0.1 while `next dev` binds localhost.
  allowedDevOrigins: ["127.0.0.1"],
  // Next's development request log includes the query string. People search would
  // write a name there. The `[site]` lines in proxy.ts and the ladder route are the log.
  logging: { incomingRequests: false },
  poweredByHeader: false,
  // No page uses next/image. This turns /_next/image into a 404 instead of an open optimizer.
  images: { unoptimized: true },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;
