import { carregarDados, expect, test } from '../apoio/integracao'
import { preencher, salvar } from '../apoio/parametros'
import type { Page } from '@playwright/test'
import type { DetalheSku } from '../../src/tipos/api'

const reais = (v: number) =>
  new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })
    .format(v)
    .replace(/\s/g, ' ')
const data = (iso: string) => iso.split('-').reverse().join('/')

const naApi = async (page: Page, sku: string, periodo: string): Promise<DetalheSku> =>
  (await page.request.get(`/api/skus/${encodeURIComponent(sku)}?periodo=${periodo}`)).json()

async function conferirComApi(page: Page, d: DetalheSku) {
  const main = page.getByRole('main')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(d.cadastro.descricao)
  for (const texto of [d.cadastro.sku, d.cadastro.marca, d.cadastro.categoria]) {
    await expect(main).toContainText(texto)
  }
  const s = d.situacao_estoque
  const situacao = page.getByRole('region', { name: 'Situação do estoque' })
  await expect(situacao).toContainText(reais(s.capital))
  if (s.ultima_venda) await expect(situacao).toContainText(data(s.ultima_venda))
  if (s.estoque_atual) {
    await expect(situacao).toContainText(`${s.estoque_atual.toLocaleString('pt-BR')} unidade`)
  }
  const sugestoes = page.getByRole('region', { name: 'Sugestões de compra' })
  const todas = sugestoes.getByRole('button', { name: /^Mostrar todas/ })
  if (await todas.isVisible()) await todas.click()
  const linhas = sugestoes.locator('tbody tr')
  await expect(linhas).toHaveCount(d.sugestoes_compra.length)
  const porData = [...d.sugestoes_compra].sort((a, b) => a.data_limite.localeCompare(b.data_limite))
  for (const [i, x] of porData.entries()) {
    await expect(linhas.nth(i)).toContainText(reais(x.valor))
    await expect(linhas.nth(i)).toContainText(data(x.data_limite))
  }
  const faltas = d.serie_diaria.filter((dia) => dia.ruptura).length
  await expect(main).toContainText(
    faltas
      ? `Faltou estoque em ${faltas} dos ${d.serie_diaria.length} dias.`
      : `Não faltou estoque nos ${d.serie_diaria.length} dias mostrados.`,
  )
}

test('de Compras para a ficha: dados da API, período, recarregar e voltar à mesma aba', async ({
  page,
  csvs,
}) => {
  await carregarDados(page, csvs)
  await page.getByRole('link', { name: 'Definir parâmetros' }).click()
  await preencher(page)
  await salvar(page).click()
  await expect(page.getByText('Parâmetros salvos.')).toBeVisible()

  await page.getByRole('link', { name: 'Compras', exact: true }).click()
  await page.getByRole('tab', { name: /^Próximas/ }).click({ timeout: 30_000 })
  const link = page.getByRole('tabpanel').locator('tbody tr').first().getByRole('link')
  await link.click()
  await expect(page).toHaveURL(/\/skus\/[^/]+\?aba=proximas$/)
  const sku = decodeURIComponent(new URL(page.url()).pathname.split('/').pop()!)

  const curta = await naApi(page, sku, '90d')
  expect(curta.sugestoes_compra.length).toBeGreaterThan(0)
  await conferirComApi(page, curta)
  await expect(page.locator('canvas')).toBeVisible()

  await page.getByRole('button', { name: 'Todo o histórico' }).click()
  const inteira = await naApi(page, sku, 'historico')
  expect(inteira.serie_diaria.length).toBeGreaterThan(curta.serie_diaria.length)
  await conferirComApi(page, inteira)

  await page.reload()
  await conferirComApi(page, inteira)
  await page.getByRole('link', { name: 'Voltar para Compras' }).click()
  await expect(page.getByRole('tab', { name: /^Próximas/ })).toHaveAttribute(
    'aria-selected',
    'true',
    { timeout: 30_000 },
  )

  // Limite do servidor: código com "/" não chega à rota da ficha.
  const barra = await page.request.get('/api/skus/A%2FB')
  expect([barra.status(), (await barra.json()).codigo]).toEqual([404, 'nao_encontrado'])
})
