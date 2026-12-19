import { defineConfig } from 'vite'

export default defineConfig({
  server: {
    host: 'localhost', port: 5174, strictPort: true,
    proxy: { '/explorer/api': 'http://127.0.0.1:8011' }
  }
})
