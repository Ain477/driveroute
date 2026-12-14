/**
 * Vite configuration. `cf dev` and `cf build` use the Cloudflare Vite plugin
 * to run and bundle the Worker in `src/index.ts`. The Django app runs inside
 * the container, so no frontend build is needed here.
 */
import { cloudflare } from "@cloudflare/vite-plugin";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [cloudflare()],
  server: {
    // Fixed port for `cf dev`. strictPort fails fast instead of silently
    // moving to another port when this one is taken.
    port: 5151,
    strictPort: true,
  },
});
