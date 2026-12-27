import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'
import { savedApi } from './demo/savedApi'

const API = process.env.CONVOSIM_API ?? 'http://127.0.0.1:8000'

export default defineConfig(({ mode }) => ({
  // The demo can be hosted under a path, as on GitHub Pages.
  base: process.env.DEMO_BASE ?? '/',
  plugins: [react(), tailwindcss(), mode === 'demo' && savedApi()],
  server: mode === 'demo' ? {} : { proxy: { '/api': { target: API, changeOrigin: true } } },
  test: { environment: 'jsdom', include: ['src/**/*.test.{ts,tsx}'] },
}))
