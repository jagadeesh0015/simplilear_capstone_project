import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/devices': process.env.VITE_API_TARGET || 'http://127.0.0.1:8000',
      '/analytics': process.env.VITE_API_TARGET || 'http://127.0.0.1:8000',
      '/auth': process.env.VITE_API_TARGET || 'http://127.0.0.1:8000',
    },
  },
})
