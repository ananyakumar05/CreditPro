import path from "path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  // The browser talks only to the Vite origin; Vite forwards /api to FastAPI.
  // This keeps auth cookies first-party whether the app is opened on
  // localhost or 127.0.0.1.
  const apiProxyTarget = env.VITE_DEV_API_PROXY_TARGET || "http://127.0.0.1:8000";

  return {
    plugins: [react(), tailwindcss()],
    resolve: {
      alias: {
        "@": path.resolve(__dirname, "./src"),
      },
    },
    server: {
      proxy: {
        "/api": { target: apiProxyTarget, changeOrigin: false },
      },
    },
    preview: {
      proxy: {
        "/api": { target: apiProxyTarget, changeOrigin: false },
      },
    },
  };
});
