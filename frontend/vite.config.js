import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// During local development, any request to /api is forwarded to the
// FastAPI backend on port 8000, so the frontend and backend can talk.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
