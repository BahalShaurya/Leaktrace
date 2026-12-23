import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
export default defineConfig({ plugins: [react()], build: { assetsInlineLimit: 0 }, // the app's security policy refuses data: fonts
  server: { proxy: { '/api': 'http://localhost:8000' } } })
