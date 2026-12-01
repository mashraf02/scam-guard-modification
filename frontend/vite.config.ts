import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import path from "node:path";

// Override when the Django API runs on a different port (e.g. 8000 is taken).
const apiTarget = process.env.SCAMGUARD_API_URL ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(__dirname, "src") } },
  server: {
    port: 5173,
    proxy: {
      "/api": { target: apiTarget, changeOrigin: true },
      "/media": { target: apiTarget, changeOrigin: true },
    },
  },
  build: {
    chunkSizeWarningLimit: 700, // recharts is isolated in its own lazily-loaded chunk
    rollupOptions: {
      output: { manualChunks: { charts: ["recharts"], motion: ["framer-motion"] } },
    },
  },
});
