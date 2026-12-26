import { gravarPeriodoDeRevisao } from '../apoio/banco'
import { carregarDados, expect, test } from '../apoio/integracao'
import { campo, preencher, salvar } from '../apoio/parametros'
import type { Page } from '@playwright/test'
import type { VisaoGeral } from '../../src/tipos/api'

// Formatação própria do teste, para não conferir o app com o código dele.
const reais = (v: number) =>
  new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })
    .format(v)
    .replace(/\s/g, ' ')

const naApi = async (page: Page): Promise<VisaoGeral> =>
  (await page.request.get('/api/visao-geral')).json()

async function salvarEVoltar(page: Page) {
  await salvar(page).click()
  await page.getByRole('link', { name: 'Ver a visão geral' }).click()
  await expect(page.getByRole('region', { name: 'Capital em produtos parados' })).toBeVisible({
    timeout: 30_000,
  })
}

async function conferirComApi(page: Page): Promise<VisaoGeral> {
  const v = await naApi(page)
  const main = page.getByRole('main')
  await expect(main).toContainText(
    `Valores exatos: ${reais(v.estoque_parado.capital_parado)} parados de ${reais(v.capital_em_estoque.total)} em estoque.`,
  )
  await expect(main).toContainText(
    `Desse total, ${reais(v.estoque_parado.excedente_valor)} são excedente`,
  )
  const legenda = page.getByRole('list', { name: 'Partes do estoque' })
  // "Sem dados para avaliar" sem item e sem valor não aparece.
  const some = (p: (typeof v.capital_em_estoque.partes)[number]) =>
    p.codigo === 'nao_avaliado' && p.skus === 0 && p.capital === 0
  const mostradas = v.capital_em_estoque.partes.filter((p) => !some(p))
  await expect(legenda.getByRole('listitem')).toHaveCount(mostradas.length)
  for (const parte of mostradas) await expect(legenda).toContainText(reais(parte.capital))

  const linha = (titulo: string) =>
    page.getByRole('listitem').filter({ has: page.getByRole('heading', { name: titulo }) })
  const { agora } = v.compras
  if (agora.sugestoes) {
    await expect(linha('1. O que comprar agora')).toContainText(reais(agora.valor))
    await expect(linha('1. O que comprar agora')).toContainText(`${agora.sugestoes} compra`)
  }
  const sem = linha('2. O que fazer com o estoque parado')
  await expect(sem).toContainText(reais(v.estoque_parado.capital_para_decidir))
  await expect(sem).toContainText(`${v.estoque_parado.para_decidir} produto`)
  await expect(page.getByText('Receita perdida por falta de estoque (ruptura)')).toContainText(
    reais(v.ruptura.ultimos_90_dias.receita_perdida),
  )
  return v
}

test('os valores são os da API e mudam depois de mudar um parâmetro', async ({ page, csvs }) => {
  await carregarDados(page, csvs)
  await page.getByRole('link', { name: 'Definir parâmetros' }).click()
  await preencher(page)
  await salvarEVoltar(page)
  const antes = await conferirComApi(page)

  await page.getByRole('link', { name: 'Parâmetros', exact: true }).click()
  await campo(page, 'Limite de cobertura').fill('30')
  await salvarEVoltar(page)
  const depois = await conferirComApi(page)

  expect(depois.estoque_parado.capital_parado).toBeGreaterThan(antes.estoque_parado.capital_parado)
  await expect(page.getByRole('main')).not.toContainText(reais(antes.estoque_parado.capital_parado))
})

test('valor antigo fora do limite: avisa, leva a Parâmetros e corrigir libera', async ({
  page,
  csvs,
}) => {
  await carregarDados(page, csvs)
  await page.getByRole('link', { name: 'Definir parâmetros' }).click()
  await preencher(page, { 'Período de revisão': '3333' }) // marca a linha deste visitante
  await salvar(page).click()
  await expect(page.getByText('Parâmetros salvos.')).toBeVisible()
  expect(gravarPeriodoDeRevisao(3333, 100000)).toBe(1)

  await page.getByRole('link', { name: 'Ver a visão geral' }).click()
  await expect(page.getByRole('alert')).toContainText('precisa ser corrigido')
  await expect(page).toHaveURL('/')
  await page.getByRole('link', { name: 'Corrigir parâmetros' }).click()

  const periodo = campo(page, 'Período de revisão')
  await expect(periodo).toHaveValue('100.000')
  await expect(periodo).toHaveAccessibleDescription(/Use no máximo 3650 dias/)
  await periodo.fill('14')
  await salvarEVoltar(page)
  await conferirComApi(page)
})
