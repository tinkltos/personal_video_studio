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
      // NOTE: no '/media' proxy rule. Stored media paths are resolved directly
      // against the API origin by mediaUrl() in src/utils/media.ts, and the
      // backend already serves /media and /uploads as StaticFiles mounts.
      // Proxying '/media' here was redundant and, because Vite matches proxy
      // contexts as a plain string prefix, it also captured other paths.
      // '/media-gallery' is a client-side React Router path, not an API path.
      // It must NOT be proxied to the backend: proxying it made a direct
      // navigation to /media-gallery return the backend's JSON 404 instead of
      // the SPA. Media files themselves are fetched directly from the API
      // origin by mediaUrl() (see src/utils/media.ts), so no rewrite is needed.
      '/uploads': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
