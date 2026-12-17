import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const api = 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  build: { outDir: '../spendsense/static', emptyOutDir: true }, // FastAPI serves the built page
  server: { proxy: { '/transactions': api, '/insights': api, '/health': api } },
})
