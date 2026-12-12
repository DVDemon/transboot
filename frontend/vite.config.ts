import { writeFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

/**
 * Идентификатор сборки. Вшивается в бандл и рядом же пишется в dist/build-id.txt,
 * чтобы backend мог отдать его через /api/version: если у открытой страницы
 * идентификатор другой — она устарела и её надо перезагрузить.
 */
const BUILD_ID = new Date().toISOString()

export default defineConfig({
  plugins: [
    react(),
    {
      name: 'transbot-build-id',
      writeBundle() {
        writeFileSync(resolve(__dirname, 'dist/build-id.txt'), BUILD_ID)
      },
    },
  ],
  define: {
    __BUILD_ID__: JSON.stringify(BUILD_ID),
  },
  base: './',
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
})
