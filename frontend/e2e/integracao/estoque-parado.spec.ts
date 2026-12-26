import { carregarDados, expect, test } from '../apoio/integracao'
import { preencher, salvar } from '../apoio/parametros'
import type { Page } from '@playwright/test'
import type { EstoqueParado, VisaoGeral } from '../../src/tipos/api'

const reais = (v: number) =>
  new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })
    .format(v)
    .replace(/\s/g, ' ')

const naApi = async <T>(page: Page, caminho: string): Promise<T> =>
  (await page.request.get(caminho)).json()

async function abrirTela(page: Page) {
  await page.getByRole('link', { name: 'Estoque parado', exact: true }).click()
  await expect(page.getByRole('tablist')).toBeVisible({ timeout: 30_000 })
}

test('totais e itens da API; decidir vale na Visão geral e na ficha; voltar a pendente', async ({
  page,
  csvs,
}) => {
  await carregarDados(page, csvs)
  await page.getByRole('link', { name: 'Definir parâmetros' }).click()
  await preencher(page)
  await salvar(page).click()
  await expect(page.getByText('Parâmetros salvos.')).toBeVisible()

  const antes = await naApi<EstoqueParado>(page, '/api/estoque-parado')
  const semDecisao = await naApi<EstoqueParado>(page, '/api/estoque-parado?decisao=para_decidir')
  const visaoAntes = await naApi<VisaoGeral>(page, '/api/visao-geral')
  await abrirTela(page)
  const main = page.getByRole('main')
  await expect(main).toContainText(`Capital parado: ${reais(antes.totais.capital_dos_skus_parados)}.`)
  await expect(main).toContainText(`Desse total, ${reais(antes.totais.excedente_total)} são excedente`)
  await expect(main).toContainText(
    `Ainda sem decisão: ${reais(semDecisao.totais_filtro.capital_dos_skus_parados)}. ` +
      `Manter custa ${reais(antes.totais.custo_anual_manter)} por ano.`,
  )
  const { para_decidir, decididos } = antes.totais.decisoes
  await expect(page.getByRole('tab')).toHaveText([
    `Para decidir (${para_decidir})`,
    `Decididos (${decididos})`,
  ])
  const itens = page.getByRole('list', { name: 'Produtos parados' }).locator('> li')
  await expect(itens).toHaveCount(para_decidir)
  const esperados = [...antes.itens].sort((a, b) => b.capital - a.capital || a.sku.localeCompare(b.sku))
  for (const [i, x] of esperados.entries()) {
    await expect(itens.nth(i)).toContainText(x.sku)
    await expect(itens.nth(i)).toContainText(reais(x.capital))
    await expect(itens.nth(i)).toContainText(reais(x.custo_anual_manter))
  }

  const alvo = esperados[0]!
  await page.getByRole('button', { name: `Decidir: ${alvo.descricao}`, exact: true }).click()
  await page.getByRole('radio', { name: 'Decidido' }).check()
  await page.getByRole('textbox', { name: 'Observação (opcional)' }).fill('Liquidar com 20%')
  await page.getByRole('button', { name: 'Salvar decisão' }).click()
  await expect(page.locator('.confirmacao')).toContainText('foi para "Decididos"')
  await expect(page.getByRole('tab', { name: `Decididos (${decididos + 1})` })).toBeVisible({
    timeout: 30_000,
  })

  await page.reload()
  await page.getByRole('tab', { name: /^Decididos/ }).click({ timeout: 30_000 })
  const decidido = page.locator(`li[data-sku="${alvo.sku}"]`)
  await expect(decidido).toContainText('Observação: Liquidar com 20%')

  const visaoDepois = await naApi<VisaoGeral>(page, '/api/visao-geral')
  expect(visaoDepois.estoque_parado.capital_para_decidir).toBeLessThan(
    visaoAntes.estoque_parado.capital_para_decidir,
  )
  await page.getByRole('link', { name: 'Visão geral', exact: true }).click()
  await expect(main).toContainText(reais(visaoDepois.estoque_parado.capital_para_decidir), {
    timeout: 30_000,
  })

  await abrirTela(page)
  await page.getByRole('tab', { name: /^Decididos/ }).click()
  await decidido.getByRole('link', { name: alvo.descricao }).click()
  const situacao = page.getByRole('region', { name: 'Situação do estoque' })
  await expect(situacao).toContainText('Decisão: decidido', { timeout: 30_000 })
  await expect(situacao).toContainText('Observação: Liquidar com 20%')
  await page.getByRole('link', { name: 'Voltar para Estoque parado' }).click()

  await page.getByRole('button', { name: `Alterar: ${alvo.descricao}` }).click({ timeout: 30_000 })
  await page.getByRole('radio', { name: 'Pendente' }).check()
  await page.getByRole('button', { name: 'Salvar decisão' }).click()
  await expect(page.locator('.confirmacao')).toContainText('foi para "Para decidir"')
  await expect(page.getByRole('tab', { name: `Para decidir (${para_decidir})` })).toBeVisible({
    timeout: 30_000,
  })
  const fim = await naApi<EstoqueParado>(page, '/api/estoque-parado')
  expect(fim.itens.find((i) => i.sku === alvo.sku)?.decisao).toBe('pendente')
})
