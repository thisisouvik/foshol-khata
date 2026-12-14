import type { NextConfig } from "next";

if (process.env.VERCEL === "1" &&
    !/^[A-Za-z][A-Za-z0-9_]{4,31}$/.test(process.env.NEXT_PUBLIC_TELEGRAM_BOT_USERNAME?.trim() ?? "")) {
  throw new Error("Set NEXT_PUBLIC_TELEGRAM_BOT_USERNAME to the public bot name without @ before deploying.");
}

const nextConfig: NextConfig = {
  output: process.env.CONTAINER_BUILD === "1" ? "standalone" : undefined,
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
