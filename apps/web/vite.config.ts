import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    exclude: ['e2e/**', 'node_modules/**'],
    setupFiles: './src/test-setup.ts',
  },
  server: {
    proxy: {
      '/api': `http://localhost:${process.env.API_PORT ?? '8000'}`,
      '/media': `http://localhost:${process.env.API_PORT ?? '8000'}`,
    },
  },
})
