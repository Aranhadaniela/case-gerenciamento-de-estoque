// Respostas simuladas da API. Os tipos vêm de src/tipos: se o formato mudar, a checagem acusa.
import { test as base, expect, type Page } from '@playwright/test'
import type { components } from '../../src/tipos/api.gerado'
import type { Situacao, UltimaCarga } from '../../src/tipos/api'
import { NOMES } from './tela'

export type CorpoDeErro = components['schemas']['ErroApi']

export const carga: UltimaCarga = {
  carregada_em: '2026-12-22T13:00:00Z',
  arquivos: NOMES.map((arquivo) => ({ arquivo, linhas_lidas: 1200, linhas_gravadas: 1200 })),
  ajustes: [{ tipo: 'dias_preenchidos', quantidade: 3, explicacao: 'dias sem leitura preenchidos' }],
}

export const vazia: Situacao = {
  tem_dados: false,
  tem_parametros: false,
  data_referencia: null,
  skus: 0,
  ultima_carga: null,
  espaco: { expira_em: null, expirado: false },
  agente: { configurado: false, liberado: false },
}

export const comDados: Situacao = {
  ...vazia,
  tem_dados: true,
  data_referencia: '2026-06-30',
  skus: 30,
  ultima_carga: carga,
  espaco: { expira_em: '2026-12-23T13:00:00Z', expirado: false },
}

export const erroApi = (codigo: string, detalhes: CorpoDeErro['detalhes'] = null): CorpoDeErro => ({
  codigo,
  mensagem: `Mensagem da API (${codigo}).`,
  detalhes,
})

/** Arquivos em memória: com a API simulada, o conteúdo não importa. */
export const arquivo = (name: string) => ({
  name,
  mimeType: 'text/csv',
  buffer: Buffer.from('coluna\nvalor\n'),
})
export const cinco = () => NOMES.map(arquivo)

const caminho = (esperado: string) => (url: URL) => url.pathname === esperado

export async function simularSituacao(page: Page, situacao: Situacao) {
  await page.route(caminho('/api/situacao'), (rota) => rota.fulfill({ json: situacao }))
}

export async function simularEnvio(page: Page, status: number, corpo: object) {
  await page.route(caminho('/api/dados'), (rota) => rota.fulfill({ status, json: corpo }))
}

/** Todo teste simulado falha se um pedido para /api escapar sem resposta simulada. */
export const test = base.extend<{ semApiDeVerdade: void }>({
  semApiDeVerdade: [
    async ({ page }, usar) => {
      const escaparam: string[] = []
      // Registrada primeiro, vale menos que as rotas que cada teste registra depois.
      await page.route(
        (url) => url.pathname.startsWith('/api/'),
        (rota) => {
          escaparam.push(rota.request().url())
          return rota.abort()
        },
      )
      await usar()
      expect(escaparam, 'pedidos sem resposta simulada').toEqual([])
    },
    { auto: true },
  ],
})
export { expect }
