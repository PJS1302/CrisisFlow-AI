/// <reference types="vitest" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev server binds 0.0.0.0 so it works in containers/preview environments,
// and proxies /api + /ws to the FastAPI backend (no cross-origin calls
// from the browser; the dev server forwards them server-side).
const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    strictPort: true,
    // allow proxied preview hosts (e2b.app etc.) as well as localhost
    allowedHosts: true,
    proxy: {
      "/api": { target: BACKEND_URL, changeOrigin: true },
      "/ws": { target: BACKEND_URL, ws: true, changeOrigin: true },
    },
  },
  build: {
    outDir: "dist",
    sourcemap: false,
    chunkSizeWarningLimit: 900,
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/tests/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
