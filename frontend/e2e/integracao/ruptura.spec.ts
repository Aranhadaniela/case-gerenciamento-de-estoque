import { carregarDados, expect, test } from '../apoio/integracao'
import { preencher, salvar } from '../apoio/parametros'
import type { Page } from '@playwright/test'
import type { Rupturas, VisaoGeral } from '../../src/tipos/api'

const reais = (v: number) =>
  new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })
    .format(v)
    .replace(/\s/g, ' ')

const naApi = async <T>(page: Page, caminho: string): Promise<T> =>
  (await page.request.get(caminho)).json()

async function conferir(page: Page, r: Rupturas) {
  const perda = page.getByRole('region', { name: 'Receita perdida estimada' })
  await expect(perda).toContainText(reais(r.totais.receita_perdida), { timeout: 30_000 })
  await expect(perda).toContainText(reais(r.totais.margem_perdida))
  await expect(perda).toContainText(`${r.totais.skus} produtos ficaram em falta`)
  await expect(perda).toContainText(`somando ${r.totais.dias_ruptura} dias.`)
  const mais = page.getByRole('button', { name: 'Mostrar mais' })
  while (await mais.isVisible()) await mais.click()
  const linhas = page.locator('tbody tr')
  await expect(linhas).toHaveCount(r.itens.length)
  for (const [i, item] of r.itens.entries()) {
    await expect(linhas.nth(i)).toContainText(item.sku)
    const celulas = linhas.nth(i).getByRole('cell')
    await expect(celulas.nth(1)).toHaveText(String(item.dias_ruptura))
    if (item.receita_perdida !== 0 || !item.dias_sem_estimativa) {
      await expect(celulas.nth(3)).toHaveText(reais(item.receita_perdida))
    } else {
      await expect(celulas.nth(3)).toHaveText('não foi possível calcular')
    }
  }
}

test('totais e itens da API nos dois períodos; igual à Visão geral; ficha e volta', async ({
  page,
  csvs,
}) => {
  await carregarDados(page, csvs)
  await page.getByRole('link', { name: 'Definir parâmetros' }).click()
  await preencher(page)
  await salvar(page).click()
  await expect(page.getByText('Parâmetros salvos.')).toBeVisible()

  const curta = await naApi<Rupturas>(page, '/api/rupturas?periodo=90d')
  const inteira = await naApi<Rupturas>(page, '/api/rupturas?periodo=historico')
  const visao = await naApi<VisaoGeral>(page, '/api/visao-geral')
  expect(curta.itens.length).toBeGreaterThan(1)
  expect(inteira.totais.dias_ruptura).toBeGreaterThan(curta.totais.dias_ruptura)
  expect(curta.totais.receita_perdida).toBe(visao.ruptura.ultimos_90_dias.receita_perdida)

  await page.getByRole('link', { name: 'Falta de estoque', exact: true }).click()
  await conferir(page, curta)
  await page.getByRole('button', { name: 'Todo o histórico' }).click()
  await conferir(page, inteira)

  const primeiro = inteira.itens[0]!
  await page.getByRole('link', { name: primeiro.descricao, exact: true }).click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(primeiro.descricao, {
    timeout: 30_000,
  })
  await expect(page.getByRole('button', { name: 'Todo o histórico' })).toHaveAttribute(
    'aria-pressed',
    'true',
  )
  await page.getByRole('link', { name: 'Voltar para Falta de estoque' }).click()
  await expect(page.getByRole('button', { name: 'Todo o histórico' })).toHaveAttribute(
    'aria-pressed',
    'true',
  )
  await conferir(page, inteira)
})
