// A tela Parâmetros, como a pessoa a usa.
import { expect, type Page } from '@playwright/test'

/** Rótulo do campo -> texto digitado. Valores fictícios. */
export const PREENCHIDO = {
  'Orçamento de 90 dias': '250.000,00',
  'Custo de capital': '12',
  Armazenagem: '1',
  'Desconto máximo': '30',
  'Classe A': '98',
  'Classe B': '95',
  'Classe C': '90',
  'Limite de cobertura': '120',
  'Período de revisão': '14',
}

export const campo = (page: Page, rotulo: string) => page.getByLabel(rotulo, { exact: true })

export const salvar = (page: Page) => page.getByRole('button', { name: 'Salvar parâmetros' })

export async function preencher(page: Page, mudancas: Partial<typeof PREENCHIDO> = {}) {
  for (const [rotulo, texto] of Object.entries({ ...PREENCHIDO, ...mudancas })) {
    await campo(page, rotulo).fill(texto)
  }
}

export async function conferir(page: Page, mudancas: Partial<typeof PREENCHIDO> = {}) {
  for (const [rotulo, texto] of Object.entries({ ...PREENCHIDO, ...mudancas })) {
    await expect(campo(page, rotulo)).toHaveValue(texto)
  }
}

export const campanha = (page: Page, numero: number) =>
  page.getByRole('group', { name: `Campanha ${numero}` })

export async function adicionarCampanha(
  page: Page,
  numero: number,
  nome: string,
  inicio: string,
  fim: string,
) {
  await page.getByRole('button', { name: 'Adicionar campanha' }).click()
  await campanha(page, numero).getByLabel('Nome').fill(nome)
  await campanha(page, numero).getByLabel('Início').fill(inicio)
  await campanha(page, numero).getByLabel('Fim').fill(fim)
}

export const confirmacaoDeSaida = (page: Page) =>
  page.getByRole('alertdialog', { name: 'Sair sem salvar?' })
