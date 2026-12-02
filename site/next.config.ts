import type { NextConfig } from "next";

// Static export: the public site is plain files reading precomputed JSON snapshots.
const nextConfig: NextConfig = {
  output: "export",
  images: { unoptimized: true },
  trailingSlash: true,
};

export default nextConfig;
