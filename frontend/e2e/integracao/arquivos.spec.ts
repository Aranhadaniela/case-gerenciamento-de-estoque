import { carregarDados, expect, test } from '../apoio/integracao'
import { enviar, escolher, item } from '../apoio/tela'

const DECIDIR = [
  'Visão geral',
  'Preparar pedidos',
  'Compras',
  'Estoque parado',
  'Falta de estoque',
  'Simulador',
]

const LENTO = { timeout: 60_000 } // conferir e gravar os arquivos leva alguns segundos

test('caminho principal: enviar os cinco arquivos e manter os dados ao recarregar', async ({
  page,
  csvs,
}) => {
  await page.goto('/')
  await expect(page).toHaveURL('/arquivos')
  await expect(page.getByRole('heading', { name: 'Suba os arquivos para começar' })).toBeVisible()
  for (const nome of DECIDIR) {
    await expect(page.getByRole('link', { name: nome, exact: true })).toBeDisabled()
  }

  await escolher(page, csvs.bons.slice(0, 3))
  await expect(item(page, 'compras.csv')).toContainText('Falta enviar')
  await expect(enviar(page)).toBeDisabled()

  await escolher(page, csvs.bons.slice(3))
  await expect(enviar(page)).toBeEnabled()
  await enviar(page).click()

  await expect(page.getByText('Última carga:')).toBeVisible(LENTO)
  await expect(item(page, 'skus.csv')).toContainText('Enviado · 30 linhas')
  await expect(page.getByRole('link', { name: 'Definir parâmetros' })).toBeVisible()
  await expect(page.getByText('Dados até 30/06/2026')).toBeVisible()

  await page.reload()
  await expect(item(page, 'skus.csv')).toContainText('Enviado · 30 linhas')
})

test('correção: data inválida, escolher só o arquivo corrigido e reenviar', async ({
  page,
  csvs,
}) => {
  await page.goto('/arquivos')
  await escolher(page, csvs.comErro)
  await enviar(page).click()

  await expect(page.getByText('Nada foi gravado.')).toBeVisible(LENTO)
  await expect(
    page.getByRole('heading', { name: 'vendas_diarias.csv: Com erros' }),
  ).toBeVisible()
  const erros = page.getByRole('region', { name: 'Erros de vendas_diarias.csv' })
  await expect(erros.getByRole('cell', { name: '2', exact: true })).toBeVisible()
  await expect(erros.getByRole('cell', { name: 'data', exact: true })).toBeVisible()
  await expect(erros.getByText('Escreva a data como AAAA-MM-DD')).toBeVisible()

  await escolher(page, csvs.bom('vendas_diarias.csv'), 'Trocar vendas_diarias.csv')
  await enviar(page).click()
  await expect(page.getByText('Última carga:')).toBeVisible(LENTO)
})

test('substituir com erro mantém os dados anteriores', async ({ page, csvs }) => {
  await carregarDados(page, csvs)
  const cargaEm = async () =>
    (await (await page.request.get('/api/situacao')).json()).ultima_carga.carregada_em
  const antes = await cargaEm()

  await page.getByRole('button', { name: 'Substituir arquivos' }).click()
  await escolher(page, csvs.comErro)
  await enviar(page).click()
  await expect(page.getByText('Nada foi gravado.')).toBeVisible(LENTO)

  expect(await cargaEm()).toBe(antes)
  await page.reload()
  await expect(item(page, 'skus.csv')).toContainText('Enviado · 30 linhas')
  await expect(page.getByText('Dados até 30/06/2026')).toBeVisible()
})

test('apagar: cancelar mantém, confirmar volta ao início', async ({ page, csvs }) => {
  await carregarDados(page, csvs)

  await page.getByRole('button', { name: 'Apagar meus dados' }).click()
  await expect(page.getByText('Não há como desfazer.')).toBeVisible()
  await page.getByRole('button', { name: 'Cancelar' }).click()
  await page.reload()
  await expect(page.getByText('Última carga:')).toBeVisible()

  await page.getByRole('button', { name: 'Apagar meus dados' }).click()
  await page.getByRole('button', { name: 'Sim, apagar tudo' }).click()
  await expect(page.getByText('Seus dados foram apagados.')).toBeVisible(LENTO)
  await expect(page.getByRole('heading', { name: 'Suba os arquivos para começar' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Suba os arquivos para começar' })).toBeVisible()
})

test('um segundo visitante não vê os dados do primeiro', async ({
  page,
  csvs,
  outroVisitante,
}) => {
  await carregarDados(page, csvs)

  await outroVisitante.goto('/arquivos')
  await expect(
    outroVisitante.getByRole('heading', { name: 'Suba os arquivos para começar' }),
  ).toBeVisible()
  await expect(outroVisitante.getByText('Última carga:')).toBeHidden()

  await page.reload()
  await expect(page.getByText('Última carga:')).toBeVisible()
})
