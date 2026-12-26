import { existsSync } from 'node:fs'
import { defineConfig, devices } from '@playwright/test'
import { PYTHON, PASTA_BACKEND } from './e2e/apoio/python.ts'

// Portas só dos testes: as de desenvolvimento (8000 e 5173) não são usadas.
export const vite = {
  command: 'npm run dev',
  env: { PORTA_WEB: '5174', URL_API: 'http://127.0.0.1:8001' },
  url: 'http://localhost:5174',
  reuseExistingServer: false,
}

// IA falsa só para os testes: nenhum deles chama uma IA de verdade.
const iaFalsa = {
  command: 'node e2e/apoio/ia-falsa.mjs',
  url: 'http://127.0.0.1:8002/saude',
  reuseExistingServer: false,
}

const api = {
  // TZ: o servidor em UTC, como costuma ser em produção; os testes de horário mudam o navegador.
  env: { IA_FALSA_URL: 'http://127.0.0.1:8002/v1/', TZ: 'UTC' },
  command: `"${PYTHON}" -m scripts.api_teste`,
  cwd: PASTA_BACKEND,
  url: 'http://127.0.0.1:8001/api/situacao',
  reuseExistingServer: false, // nunca reaproveitar uma API que pode estar no banco principal
  stdout: 'ignore' as const,
  stderr: 'pipe' as const,
}

if (!existsSync(PASTA_BACKEND)) throw new Error('Pasta backend/ não encontrada.')

export default defineConfig({
  testDir: './e2e',
  forbidOnly: true,
  reporter: [['list'], ['html', { open: 'never' }]],
  expect: { timeout: 10_000 },
  use: {
    ...devices['Desktop Chrome'],
    baseURL: 'http://localhost:5174',
    locale: 'pt-BR',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    { name: 'simulados', testDir: './e2e/simulados', fullyParallel: true },
    // Um por vez: todos usam o mesmo banco.
    { name: 'integracao', testDir: './e2e/integracao', workers: 1, timeout: 90_000 },
  ],
  webServer: [iaFalsa, api, vite],
})
