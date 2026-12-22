import { carregarDados, expect, test } from '../apoio/integracao'
import {
  adicionarCampanha,
  campanha,
  campo,
  conferir,
  preencher,
  salvar,
} from '../apoio/parametros'
import { enviar, escolher } from '../apoio/tela'
import type { Page } from '@playwright/test'

async function salvarEConfirmar(page: Page) {
  await salvar(page).click()
  await expect(page.getByText('Parâmetros salvos.')).toBeVisible()
}

const naApi = async (page: Page) => (await page.request.get('/api/parametros')).json()

test('caminho principal: enviar os CSVs, definir os parâmetros e liberar o menu', async ({
  page,
  csvs,
}) => {
  await carregarDados(page, csvs)
  await page.getByRole('link', { name: 'Definir parâmetros' }).click()
  await expect(campo(page, 'Orçamento de 90 dias')).toHaveValue('')
  await preencher(page)
  await salvarEConfirmar(page)

  await expect(page.getByRole('link', { name: 'Ver a visão geral' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Compras', exact: true })).toBeEnabled()

  await page.reload()
  await conferir(page)
  await page.getByRole('link', { name: 'Compras', exact: true }).click()
  await expect(page).toHaveURL('/compras')
})

test('ordem inversa: parâmetros antes dos CSVs continuam depois do envio', async ({
  page,
  csvs,
}) => {
  await page.goto('/parametros')
  await preencher(page)
  await salvarEConfirmar(page)
  await expect(page.getByRole('link', { name: 'Compras', exact: true })).toBeDisabled()

  await page.getByRole('link', { name: 'Enviar arquivos' }).click()
  await escolher(page, csvs.bons)
  await enviar(page).click()
  await expect(page.getByRole('link', { name: 'Ver a visão geral' })).toBeVisible({
    timeout: 60_000,
  })

  await page.getByRole('link', { name: 'Parâmetros' }).click()
  await conferir(page)
})

test('campanha: adicionar, recarregar com as mesmas datas, remover', async ({ page }) => {
  await page.goto('/parametros')
  await preencher(page)
  await adicionarCampanha(page, 1, 'Liquida de teste', '2026-11-20', '2026-11-30')
  await salvarEConfirmar(page)

  await page.reload()
  await expect(campanha(page, 1).getByLabel('Nome')).toHaveValue('Liquida de teste')
  await expect(campanha(page, 1).getByLabel('Início')).toHaveValue('2026-11-20')
  await expect(campanha(page, 1).getByLabel('Fim')).toHaveValue('2026-11-30')

  await page.getByRole('button', { name: 'Remover campanha 1' }).click()
  await salvarEConfirmar(page)
  await page.reload()
  await expect(page.getByText('Nenhuma campanha.')).toBeVisible()
  expect((await naApi(page)).campanhas).toEqual([])
})

test('porcentagem: fração certa na API e o mesmo número na tela', async ({ page }) => {
  const digitado = {
    'Custo de capital': '12,5',
    Armazenagem: '7',
    'Desconto máximo': '0,07',
    'Classe A': '99,9',
    'Classe B': '57',
  }
  await page.goto('/parametros')
  await preencher(page, digitado)
  await salvarEConfirmar(page)

  expect(await naApi(page)).toMatchObject({
    custo_capital_ano: 0.125,
    custo_armazenagem_mes: 0.07,
    desconto_maximo: 0.0007,
    nivel_servico: { A: 0.999, B: 0.57 },
  })
  await conferir(page, digitado)
  await page.reload()
  await conferir(page, digitado)
})
