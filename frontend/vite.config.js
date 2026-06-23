import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/analyze': 'http://localhost:8000',
      '/history': 'http://localhost:8000',
      '/resume': 'http://localhost:8000',
      '/pending-reviews': 'http://localhost:8000',
      '/analyze/stream': 'http://localhost:8000',
      '/ingest': 'http://localhost:8000',
      '/accuracy': 'http://localhost:8000',
      '/backtest': 'http://localhost:8000',
      '/explain': 'http://localhost:8000',
      '/calibration': 'http://localhost:8000'
    }
  }
})
