// API de verdade: CSVs fictícios numa pasta temporária e limpeza do espaço de cada visitante.
import { execFileSync } from 'node:child_process'
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { test as base, expect, type BrowserContext, type Page } from '@playwright/test'
import { PASTA_BACKEND, PYTHON } from './python'
import { enviar, escolher, NOMES } from './tela'

interface Csvs {
  bons: string[]
  /** Um dos cinco pelo nome. */
  bom: (nome: string) => string
  /** vendas_diarias.csv com uma data inválida na linha 2. */
  vendasComErro: string
  comErro: string[]
}

async function apagarEspaco(contexto: BrowserContext) {
  // toPass: se o teste falhou no meio de um envio, a API responde 409 até ele acabar.
  await expect(async () => {
    const resposta = await contexto.request.delete('/api/espaco')
    expect(resposta.status()).toBe(204)
  }).toPass({ timeout: 30_000 })
}

export const test = base.extend<
  { limpeza: void; outroVisitante: Page },
  { csvs: Csvs }
>({
  csvs: [
    async ({}, usar) => {
      const pasta = mkdtempSync(join(tmpdir(), 'e2e-csv-'))
      try {
        execFileSync(PYTHON, ['-m', 'scripts.gerar_exemplo', pasta], {
          cwd: PASTA_BACKEND,
          stdio: 'ignore',
        })
        const bom = (nome: string) => join(pasta, nome)
        mkdirSync(join(pasta, 'erro'))
        const vendasComErro = join(pasta, 'erro', 'vendas_diarias.csv')
        const linhas = readFileSync(bom('vendas_diarias.csv'), 'utf8').split('\n')
        const colunas = linhas[1]!.split(',')
        colunas[1] = '31/12/2025'
        linhas[1] = colunas.join(',')
        writeFileSync(vendasComErro, linhas.join('\n'))

        const bons = NOMES.map(bom)
        const comErro = NOMES.map((n) => (n === 'vendas_diarias.csv' ? vendasComErro : bom(n)))
        await usar({ bons, bom, vendasComErro, comErro })
      } finally {
        rmSync(pasta, { recursive: true, force: true })
      }
    },
    { scope: 'worker' },
  ],
  limpeza: [
    async ({ context }, usar) => {
      await usar()
      await apagarEspaco(context)
    },
    { auto: true },
  ],
  outroVisitante: async ({ browser }, usar) => {
    const contexto = await browser.newContext()
    await usar(await contexto.newPage())
    await apagarEspaco(contexto)
    await contexto.close()
  },
})
export { expect }

/** Envia os cinco arquivos válidos e espera a tela com os dados. */
export async function carregarDados(page: Page, csvs: Csvs) {
  await page.goto('/arquivos')
  await escolher(page, csvs.bons)
  await enviar(page).click()
  await expect(page.getByText('Arquivos aceitos. Os dados foram gravados.')).toBeVisible({
    timeout: 60_000,
  })
}
