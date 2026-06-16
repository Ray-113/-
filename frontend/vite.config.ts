import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      '/stream_ask': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      '/generate_plan': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      '/login': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      '/register': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      '/get_session_history': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      '/save_session_message': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
