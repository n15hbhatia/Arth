/** @type {import('next').NextConfig} */
const backend = process.env.BACKEND_URL || "http://localhost:8000";
const preview = process.env.NEXT_PUBLIC_PREVIEW === "1";

const nextConfig = preview
  ? { output: "export", assetPrefix: "./", images: { unoptimized: true } }   // static demo preview
  : {
      output: "standalone",
      async rewrites() {
        // The browser only talks to /api on this origin; the backend URL and all keys stay server-side.
        return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
      },
    };
export default nextConfig;
