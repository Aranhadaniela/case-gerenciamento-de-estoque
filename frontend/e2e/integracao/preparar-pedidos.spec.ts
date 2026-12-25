// Com a API de verdade e a IA falsa (e2e/apoio/ia-falsa.mjs).
import { readFileSync } from 'node:fs'
import { carregarDados, expect, test } from '../apoio/integracao'
import { campo, preencher, salvar } from '../apoio/parametros'
import type { Page } from '@playwright/test'
import type { RodadaDoAgente } from '../../src/tipos/api'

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

  const [primeiro, segundo] = [r.rascunhos[0]!, r.rascunhos[1]!]
  await page.getByRole('button', { name: `Aprovar: ${primeiro.nome_fornecedor}` }).click()
  await expect(pedidos.nth(0).locator('.situacao')).toHaveText('Aprovado')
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
  await expect(page.getByRole('alert')).toContainText('mudaram desde esta preparação', {
    timeout: 30_000,
  })
})
