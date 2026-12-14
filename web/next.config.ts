import type { NextConfig } from "next";
const config: NextConfig = {
  outputFileTracingIncludes: { "/**": ["./data/**/*"] },
  async redirects() {
    return [
      // The detail page is kept in app/_deal but not published for now.
      { source: "/deal", destination: "/", permanent: false },
      { source: "/generate", destination: "/", permanent: false },
      { source: "/findings", destination: "/", permanent: false },
      { source: "/method", destination: "/about", permanent: false },
    ];
  },
};
export default config;
