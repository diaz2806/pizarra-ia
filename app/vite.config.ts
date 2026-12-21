import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  return {
    plugins: [react()],
    // GitHub Pages sirve la demo bajo `/pizarra-ia/`: se indica con VITE_BASE.
    base: process.env.VITE_BASE ?? env.VITE_BASE ?? '/',
    // La API de T20 solo abre CORS a este origen.
    server: { port: 5173 },
  }
})
