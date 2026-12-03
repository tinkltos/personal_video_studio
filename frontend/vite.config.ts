import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      // NOTE: no '/media' proxy rule here. `mediaUrl()` in src/utils/media.ts
      // resolves stored paths directly against the API origin
      // (VITE_API_ORIGIN / http://localhost:8000), which already serves
      // `/media` and `/uploads` as StaticFiles mounts. Proxying '/media' here
      // was redundant, and because Vite matches proxy contexts as a plain
      // string prefix, '/media-gallery' matched it too: the SPA route was
      // rewritten to `/api/media-gallery` and received a backend JSON 404
      // instead of the React app.
      '/uploads': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
