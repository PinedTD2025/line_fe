/// <reference types="vitest" />
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5273,
    strictPort: true,
    // Dev-only: allow any Host header so the LIFF WebView's request via the
    // rotating ngrok URL passes Vite's DNS-rebinding guard. The Vite dev server
    // is never exposed to the public internet outside of ngrok in our setup.
    allowedHosts: true,
    proxy: {
      '/api': { target: 'http://localhost:8273', changeOrigin: true },
      // Ops endpoints live at the backend root, not under /api — proxy them
      // explicitly so they're reachable through the tunnel for smoke checks.
      '/healthz': { target: 'http://localhost:8273', changeOrigin: true },
      '/readyz': { target: 'http://localhost:8273', changeOrigin: true },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/setupTests.ts'],
  },
});
