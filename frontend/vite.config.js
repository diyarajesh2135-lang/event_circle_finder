import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In development the API is proxied so no CORS or absolute URLs are needed.
// Override the target with VITE_PROXY_TARGET; in production set VITE_API_URL.
export default defineConfig(({ mode }) => ({
  plugins: [react()],
  server: {
    proxy: {
      '/api': (globalThis.process?.env.VITE_PROXY_TARGET) || 'http://127.0.0.1:8000',
    },
  },
  build: { sourcemap: mode !== 'production' },
}))
