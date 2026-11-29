import type { NextConfig } from "next";

// As in PakashAgent: the browser calls /api/*, Next proxies it to FastAPI,
// so there is one origin and no CORS. Baked in at build time (rewrites() is
// serialized into the build), so Docker passes it as a build arg.
const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  reactStrictMode: false,
  // A model call can take minutes on a local server.
  experimental: { proxyTimeout: 600_000 },
  async rewrites() {
    // The service has no /api prefix of its own: strip it.
    return [{ source: "/api/:path*", destination: `${BACKEND_URL}/:path*` }];
  },
};

export default nextConfig;
