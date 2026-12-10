import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  // La API de T20 solo abre CORS a este origen.
  server: { port: 5173 },
})
