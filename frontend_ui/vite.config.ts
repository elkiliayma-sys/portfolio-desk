import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// In development the frontend (port 5173) forwards API and WebSocket calls to the FastAPI
// backend (port 8000). We use 127.0.0.1 rather than "localhost": on Windows, "localhost" can
// resolve to IPv6 (::1) while uvicorn only listens on IPv4.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/ws': { target: 'http://127.0.0.1:8000', ws: true, changeOrigin: true },
    },
  },
});
