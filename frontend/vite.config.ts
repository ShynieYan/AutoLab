import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react],
  server: {
    proxy: {
      "/api": process.env.AUTOLAB_API_TARGET || "http://localhost:8011",
      "/health": process.env.AUTOLAB_API_TARGET || "http://localhost:8011"
    }
  }
});

