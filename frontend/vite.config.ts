/**
 * Vite configuration for the React map UI in `frontend/`.
 *
 * - `npm run ui:dev` serves the app on port 5173 and proxies `/api` to the Django
 *   dev server on port 8000 (`python manage.py runserver 8000`).
 * - `npm run ui:build` writes the production bundle to `fuel/static/fuel/app/`.
 *   Django serves it from `/static/fuel/app/` through WhiteNoise, and the Docker
 *   image builds it in a Node stage (see `Dockerfile`).
 */
import react from '@vitejs/plugin-react';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vitest/config';

export default defineConfig(({ command }) => ({
  root: fileURLToPath(new URL('.', import.meta.url)),
  // The bundle is served under /static/ by Django. The dev server runs at the root.
  base: command === 'build' ? '/static/fuel/app/' : '/',
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.{test,spec}.{ts,tsx}'],
    coverage: {
      provider: 'v8',
      // Floor covers the tested surfaces; App.tsx and the entrypoint stay out of scope.
      include: ['src/api.ts', 'src/format.ts', 'src/components/**/*.{ts,tsx}'],
      exclude: ['src/**/*.test.{ts,tsx}'],
      thresholds: { lines: 80, functions: 75, branches: 80, statements: 80 },
    },
  },
  build: {
    outDir: fileURLToPath(new URL('../fuel/static/fuel/app', import.meta.url)),
    emptyOutDir: true,
  },
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
}));
