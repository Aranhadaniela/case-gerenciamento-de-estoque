// Só os testes simulados: sobe apenas o Vite. Não precisa de Python, API nem banco.
import { defineConfig } from '@playwright/test'
import base, { vite } from './playwright.config.ts'

export default defineConfig({
  ...base,
  projects: base.projects!.filter((projeto) => projeto.name === 'simulados'),
  webServer: vite,
})
