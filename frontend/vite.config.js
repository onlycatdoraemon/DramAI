import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 3000,
    proxy: {
      '/api/sd-webui-proxy': {
        target: 'http://localhost:7860',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api\/sd-webui-proxy/, '')
      },
      '/api/gpt-sovits/train-proxy': {
        target: 'http://localhost:9874',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api\/gpt-sovits\/train-proxy/, '')
      },
      '/api/gpt-sovits/inference-proxy': {
        target: 'http://localhost:9872',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api\/gpt-sovits\/inference-proxy/, '')
      },
      '/api': {
        target: 'http://localhost:5000',
        changeOrigin: true
      },
      '/uploads': {
        target: 'http://localhost:5000',
        changeOrigin: true
      }
    }
  }
})
