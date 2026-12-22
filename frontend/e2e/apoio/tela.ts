// Ações repetidas, feitas como a pessoa faz.
import type { Page } from '@playwright/test'

export const NOMES = [
  'skus.csv',
  'fornecedores.csv',
  'vendas_diarias.csv',
  'estoque_diario.csv',
  'compras.csv',
]

/** Clica em um botão que abre a janela de arquivos e entrega os arquivos a ela. */
export async function escolher(
  page: Page,
  arquivos: Parameters<import('@playwright/test').FileChooser['setFiles']>[0],
  botao = 'Escolher arquivos',
) {
  const janela = page.waitForEvent('filechooser')
  await page.getByRole('button', { name: botao, exact: true }).click()
  await (await janela).setFiles(arquivos)
}

export const enviar = (page: Page) => page.getByRole('button', { name: 'Enviar arquivos' })

/** A linha de um dos cinco arquivos na lista de seleção. */
export const item = (page: Page, nome: string) =>
  page.getByRole('listitem').filter({ has: page.getByText(nome, { exact: true }) })

/** Quanto a página passa da largura da janela (0 ou menos = não rola para o lado). */
export const sobraLateral = (page: Page) =>
  page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  )
