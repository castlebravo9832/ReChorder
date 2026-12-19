import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Separate output keeps the desktop package and its privacy policy independent.
export default defineConfig({
  root: "web",
  publicDir: "public",
  plugins: [react()],
  build: { outDir: "../../backend/web_static", emptyOutDir: true },
});
