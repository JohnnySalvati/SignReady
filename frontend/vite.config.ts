import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Igual que FactuMov: el backend se sirve bajo `/api` y el proxy del dev server lo imita, así
// el navegador ve un solo origen y no hace falta CORS. En producción lo hace `nginx.conf`.
export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5174,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
