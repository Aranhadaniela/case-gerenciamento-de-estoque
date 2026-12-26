// Com a API de verdade e a IA falsa (e2e/apoio/ia-falsa.mjs).
import { readFileSync } from 'node:fs'
import { carregarDados, expect, test } from '../apoio/integracao'
import { campo, preencher, salvar } from '../apoio/parametros'
import type { Page } from '@playwright/test'
import type {
  ComprasSugeridas,
  RodadaDoAgente,
  Situacao,
  VisaoGeral,
} from '../../src/tipos/api'

const reais = (v: number) =>
  new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })
    .format(v)
    .replace(/\s/g, ' ')

const ultima = async (page: Page): Promise<RodadaDoAgente> =>
  (await page.request.get('/api/agente/rodadas/ultima')).json()

/** Os valores de uma coluna de um CSV dos dados fictícios. */
function coluna(caminho: string, nome: string) {
  const [cabecalho, ...linhas] = readFileSync(caminho, 'utf8').trim().split(/\r?\n/)
  const i = cabecalho!.split(',').indexOf(nome)
  expect(i).toBeGreaterThanOrEqual(0)
  return [...new Set(linhas.map((l) => l.split(',')[i]!))]
}

test.describe('servidor em UTC, navegador em São Paulo', () => {
  test.use({ timezoneId: 'America/Sao_Paulo' })

  const naTela = (instante: string) =>
    new Intl.DateTimeFormat('pt-BR', {
      timeZone: 'America/Sao_Paulo',
      dateStyle: 'short',
      timeStyle: 'short',
    }).format(new Date(instante))

  test('horários com fuso; o aprovado continua depois de outra preparação', async ({
    page,
    csvs,
  }) => {
    await carregarDados(page, csvs)
    const situacao: Situacao = await (await page.request.get('/api/situacao')).json()
    const carga = situacao.ultima_carga!.carregada_em
    // A API de teste roda em UTC (playwright.config.ts). O vencimento vem de uma coluna com fuso,
    // no fuso da sessão do banco: basta ter um.
    expect(carga).toMatch(/(Z|\+00:00)$/)
    expect(situacao.espaco.expira_em).toMatch(/(Z|[+-]\d\d:\d\d)$/)
    await expect(page.getByRole('main')).toContainText(naTela(carga))
    await expect(page.getByRole('main')).toContainText(naTela(situacao.espaco.expira_em!))

    await page.getByRole('link', { name: 'Definir parâmetros' }).click()
    await preencher(page)
    await salvar(page).click()
    await expect(page.getByText('Parâmetros salvos.')).toBeVisible()
    await page.getByRole('link', { name: 'Preparar pedidos', exact: true }).click()
    const rodar = async () => {
      await page.getByRole('button', { name: 'Preparar pedidos' }).click()
      await page.getByRole('checkbox').check()
      await page.getByRole('button', { name: 'Enviar e preparar' }).click()
      await expect(page.getByRole('status').filter({ hasText: 'Pedidos preparados.' })).toBeVisible({
        timeout: 60_000,
      })
    }
    await rodar()
    const primeira = await ultima(page)
    expect(primeira.iniciada_em).toMatch(/(Z|\+00:00)$/)
    await expect(page.getByRole('main')).toContainText(naTela(primeira.iniciada_em))

    const pedido = primeira.rascunhos[0]!
    await page.getByRole('button', { name: `Aprovar: ${pedido.nome_fornecedor}` }).click()
    await expect(page.getByRole('article').first().locator('.situacao')).toHaveText(/^Aprovado em /)

    await rodar()
    const segunda = await ultima(page)
    expect(segunda.aprovados_anteriores.map((d) => d.id)).toEqual([pedido.id])
    const grupo = page.locator('details', { hasText: 'Aprovados antes' })
    await grupo.locator('summary').click()
    await expect(grupo).toContainText(naTela(segunda.aprovados_anteriores[0]!.decidido_em!))
    await grupo.getByRole('button', { name: `Ver mensagem: ${pedido.nome_fornecedor}` }).click()
    await expect(grupo.getByRole('textbox')).toHaveValue(new RegExp(pedido.itens[0]!.sku))
    await grupo.getByRole('button', { name: `Descartar: ${pedido.nome_fornecedor}` }).click()
    await grupo.getByRole('button', { name: 'Descartar pedido' }).click()
    await expect(grupo).toHaveCount(0) // sai na hora, sem precisar recarregar
    await page.reload()
    await expect(page.getByRole('article').first()).toBeVisible({ timeout: 30_000 })
    await expect(page.getByText('Aprovados antes', { exact: true })).toHaveCount(0)
  })
})

test('rodar, aprovar, ver a mensagem, descartar, recarregar e ficar desatualizado', async ({
  page,
  csvs,
}) => {
  await carregarDados(page, csvs)
  await page.getByRole('link', { name: 'Definir parâmetros' }).click()
  await preencher(page)
  await salvar(page).click()
  await expect(page.getByText('Parâmetros salvos.')).toBeVisible()

  await page.getByRole('link', { name: 'Preparar pedidos', exact: true }).click()
  await page.getByRole('button', { name: 'Preparar pedidos' }).click()
  await page.getByRole('checkbox').check()
  await page.getByRole('button', { name: 'Enviar e preparar' }).click()
  await expect(page.getByRole('heading', { name: 'Resultado' })).toBeVisible({ timeout: 60_000 })

  const r = await ultima(page)
  expect(r.status).toBe('concluida')
  expect(r.passos.filter((p) => !p.ok)).toEqual([])
  expect(r.rascunhos.length).toBeGreaterThanOrEqual(2)
  const pedidos = page.getByRole('article')
  await expect(pedidos).toHaveCount(r.rascunhos.length)
  for (const [i, d] of r.rascunhos.entries()) {
    await expect(pedidos.nth(i).locator('h3')).toHaveText(`${d.nome_fornecedor} (${d.fornecedor})`)
    await expect(pedidos.nth(i)).toContainText(reais(d.valor_total))
    await expect(pedidos.nth(i).locator('tbody tr')).toHaveCount(d.itens.length)
  }

  // A IA falsa escolhe noventa e oito; o Simulador, noventa e nove: a tela diz a diferença.
  await expect(page.getByRole('main')).toContainText(
    'O Simulador indica 99% para todos, pelo maior ganho líquido.',
  )

  // Riscos, frases do resumo e comparação vêm do app.
  await expect(page.getByRole('main')).toContainText('Folga curta: chega em 08/07/2026')
  await expect(page.getByRole('main')).toContainText('Principal risco, na escolha do agente: SKU-015.')
  await expect(page.getByRole('main')).toContainText('fora do orçamento')
  await expect(page.getByRole('main')).toContainText('Margem perdida estimada em 90 dias:')

  const [primeiro, segundo] = [r.rascunhos[0]!, r.rascunhos[1]!]
  await page.getByRole('button', { name: `Aprovar: ${primeiro.nome_fornecedor}` }).click()
  await expect(pedidos.nth(0).locator('.situacao')).toHaveText(/^Aprovado em /)
  await page.getByRole('button', { name: `Ver mensagem: ${primeiro.nome_fornecedor}` }).click()
  const mensagem = page.getByRole('textbox', { name: `Mensagem para ${primeiro.nome_fornecedor}` })
  await expect(mensagem).toHaveValue(new RegExp(primeiro.itens[0]!.sku))
  await expect(mensagem).toHaveValue(new RegExp(primeiro.itens[0]!.descricao))

  await page.getByRole('button', { name: `Descartar: ${segundo.nome_fornecedor}` }).click()
  await page.getByRole('button', { name: 'Descartar pedido' }).click()
  await expect(pedidos.nth(1).locator('.situacao')).toHaveText('Descartado')

  const situacoes = await pedidos.locator('.situacao').allTextContents()
  await page.reload()
  await expect(pedidos.locator('.situacao')).toHaveText(situacoes, { timeout: 30_000 })

  // O que a IA recebeu: códigos e números, nunca marca, descrição ou nome de fornecedor.
  const recebido = await (await page.request.get('http://127.0.0.1:8002/recebido')).text()
  expect(recebido).toContain(primeiro.itens[0]!.sku)
  const proibidos = [
    ...coluna(csvs.bom('skus.csv'), 'descricao'),
    ...coluna(csvs.bom('skus.csv'), 'marca'),
    ...coluna(csvs.bom('skus.csv'), 'categoria'),
    ...coluna(csvs.bom('fornecedores.csv'), 'nome_fornecedor'),
  ]
  expect(proibidos.length).toBeGreaterThan(30)
  expect(proibidos.filter((texto) => recebido.includes(texto))).toEqual([])

  await page.getByRole('link', { name: 'Parâmetros', exact: true }).click()
  await campo(page, 'Orçamento de 90 dias').fill('240.000,00')
  await salvar(page).click()
  await expect(page.getByText('Parâmetros salvos.')).toBeVisible()
  await page.getByRole('link', { name: 'Preparar pedidos', exact: true }).click()
  const pendente = r.rascunhos[2]
  const alvo = pendente
    ? page.getByRole('button', { name: `Aprovar: ${pendente.nome_fornecedor}` })
    : page.getByRole('button', { name: `Descartar: ${primeiro.nome_fornecedor}` })
  await alvo.click()
  if (!pendente) await page.getByRole('button', { name: 'Descartar pedido' }).click()
  await expect(page.getByRole('alert')).toContainText(/Os dados ou os parâmetros mudaram desde/, {
    timeout: 30_000,
  })
})

test('aprovar marca a compra nas outras telas; mudar um parâmetro tira a marca e avisa', async ({
  page,
  csvs,
}) => {
  await carregarDados(page, csvs)
  await page.getByRole('link', { name: 'Definir parâmetros' }).click()
  await preencher(page)
  await salvar(page).click()
  await expect(page.getByText('Parâmetros salvos.')).toBeVisible()
  const agora = async () =>
    ((await (await page.request.get('/api/visao-geral')).json()) as VisaoGeral).compras.agora
  const antes = await agora()

  await page.getByRole('link', { name: 'Preparar pedidos', exact: true }).click()
  await page.getByRole('button', { name: 'Preparar pedidos' }).click()
  await page.getByRole('checkbox').check()
  await page.getByRole('button', { name: 'Enviar e preparar' }).click()
  await expect(page.getByRole('heading', { name: 'Resultado' })).toBeVisible({ timeout: 60_000 })
  const pedido = (await ultima(page)).rascunhos[0]!
  await page.getByRole('button', { name: `Aprovar: ${pedido.nome_fornecedor}` }).click()
  await expect(page.getByRole('article').first().locator('.situacao')).toHaveText(/^Aprovado em /)

  const depois = await agora()
  expect(depois.ja_aprovadas).toBeGreaterThan(0)
  expect(depois.sugestoes).toBe(antes.sugestoes - depois.ja_aprovadas)
  await page.getByRole('link', { name: 'Visão geral', exact: true }).click()
  await expect(page.getByRole('main')).toContainText(/já (foi |foram )?aprovada/)

  const compras = (await (
    await page.request.get('/api/compras-sugeridas')
  ).json()) as ComprasSugeridas
  const marcadas = compras.sugestoes.filter((s) => s.ja_aprovada)
  expect(marcadas).toHaveLength(pedido.itens.length)
  const marca = page.getByRole('tabpanel').getByText('Já aprovada', { exact: true })
  await page.getByRole('link', { name: 'Compras', exact: true }).click()
  await expect(marca).toHaveCount(marcadas.filter((s) => s.grupo === 'agora').length)
  await page.goto(`/skus/${marcadas[0]!.sku}`)
  await expect(
    page.getByRole('region', { name: 'Sugestões de compra' }).getByText('Já aprovada'),
  ).toBeVisible({ timeout: 30_000 })

  await page.getByRole('link', { name: 'Parâmetros', exact: true }).click()
  await campo(page, 'Orçamento de 90 dias').fill('240.000,00')
  await salvar(page).click()
  await expect(page.getByText('Parâmetros salvos.')).toBeVisible()
  await page.getByRole('link', { name: 'Compras', exact: true }).click()
  await expect(page.getByRole('main')).toContainText('Há 1 pedido aprovado antes de')
  await expect(marca).toHaveCount(0)
  await page.getByRole('link', { name: 'Ver em Preparar pedidos' }).click()
  await expect(page.getByRole('article').first()).toBeVisible({ timeout: 30_000 })
})
