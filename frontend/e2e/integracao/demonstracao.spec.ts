import { expect, test } from '../apoio/integracao'
import { enviar, escolher } from '../apoio/tela'

const LENTO = { timeout: 60_000 }
const faixa = 'Modo demonstração: dados fictícios'

test('demonstração: do zero até a Visão geral, com a faixa em todas as telas', async ({
  page,
  csvs,
  outroVisitante,
}) => {
  await page.goto('/')
  await expect(page).toHaveURL('/arquivos')
  await expect(page.getByRole('button', { name: 'Importar meus dados' })).toBeVisible()
  await page.getByRole('button', { name: 'Explorar demonstração' }).click()

  await expect(page.getByRole('heading', { name: 'Visão geral', level: 1 })).toBeVisible(LENTO)
  await expect(page).toHaveURL('/')
  await expect(page.getByRole('heading', { name: 'Capital em produtos parados' })).toBeVisible(LENTO)
  for (const tela of ['/compras', '/estoque-parado', '/simulador', '/parametros', '/arquivos', '/']) {
    await page.goto(tela)
    await expect(page.getByText(faixa)).toBeVisible()
  }

  await outroVisitante.goto('/arquivos')
  await expect(outroVisitante.getByRole('heading', { name: 'Comece por aqui' })).toBeVisible()
  await expect(outroVisitante.getByText(faixa)).toBeHidden()

  // A faixa leva direto à escolha dos arquivos; depois do envio próprio, ela some.
  await page.getByRole('link', { name: 'Importar meus dados' }).click()
  await expect(page.getByRole('heading', { name: 'Importar meus dados', level: 1 })).toBeVisible()
  await expect(page).toHaveURL('/arquivos')
  await escolher(page, csvs.bons)
  await enviar(page).click()
  await expect(page.getByText('Arquivos aceitos. Os dados foram gravados.')).toBeVisible(LENTO)
  await expect(page.getByText(faixa)).toBeHidden()
  await expect(page.getByText('Os parâmetros ainda são os de exemplo.')).toBeVisible()

  await page.getByRole('link', { name: 'Conferir parâmetros' }).click()
  await page.getByRole('button', { name: 'Salvar parâmetros' }).click()
  await expect(page.getByText('Os parâmetros ainda são os de exemplo.')).toBeHidden()
})

test('baixar arquivos de exemplo entrega o zip', async ({ page }) => {
  await page.goto('/arquivos')
  const baixando = page.waitForEvent('download')
  await page.getByRole('link', { name: 'Baixar arquivos de exemplo' }).click()
  expect((await baixando).suggestedFilename()).toBe('dados_ficticios.zip')
})
