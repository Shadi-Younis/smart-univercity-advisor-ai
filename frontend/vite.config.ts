import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/agent': 'http://localhost:5000',
      '/auth': 'http://localhost:5000',
      '/students': 'http://localhost:5000',
      '/courses': 'http://localhost:5000',
      '/enrollments': 'http://localhost:5000',
    },
  },
})
