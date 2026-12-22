import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// Os testes de navegador usam outras portas, por estas variáveis.
const porta = Number(process.env.PORTA_WEB ?? 5173)
const api = process.env.URL_API ?? 'http://127.0.0.1:8000'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    // O backend só aceita a origem http://localhost:5173.
    port: porta,
    strictPort: true,
    proxy: {
      // changeOrigin false: o Host não é reescrito. Origin e cookie passam como vieram.
      '/api': { target: api, changeOrigin: false },
    },
  },
})
