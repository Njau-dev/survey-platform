/** @type {import("next").NextConfig} */
const nextConfig = {
  // The standalone output contains only the files needed by the production server.
  output: "standalone",
  // Keep the live dev compiler isolated from production builds in this bind-mounted workspace.
  distDir:
    process.env.NEXT_DIST_DIR ??
    (process.env.NODE_ENV === "development" ? ".next-dev" : ".next"),
  async headers() {
    return [
      {
        source: "/s/:path*",
        headers: [
          { key: "Referrer-Policy", value: "no-referrer" },
          { key: "Cache-Control", value: "no-store" },
        ],
      },
    ];
  },
};

module.exports = nextConfig;
