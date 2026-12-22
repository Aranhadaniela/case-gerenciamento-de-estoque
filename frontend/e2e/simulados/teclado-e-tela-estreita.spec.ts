import type { Locator, Page } from '@playwright/test'
import type { ArquivoComErros } from '../../src/tipos/api'
import {
  carga,
  cinco,
  comDados,
  erroApi,
  expect,
  simularEnvio,
  simularSituacao,
  test,
  vazia,
} from '../apoio/simular'
import { enviar, escolher, sobraLateral } from '../apoio/tela'

/** Aperta Tab (ou Shift+Tab) até chegar ao alvo, conferindo o foco visível em cada parada. */
async function irAte(page: Page, alvo: Locator, tecla = 'Tab') {
  for (let i = 0; i < 30; i++) {
    await page.keyboard.press(tecla)
    const foco = page.locator(':focus')
    if (await foco.count()) await expect(foco).toHaveCSS('outline-style', 'solid')
    if (await alvo.evaluate((e) => e === document.activeElement)) return
  }
  throw new Error(`Não cheguei a ${alvo} só com ${tecla}`)
}

test('só com o teclado: escolher, enviar e confirmar a exclusão', async ({ page }) => {
  await simularSituacao(page, vazia)
  await simularEnvio(page, 200, carga)
  await page.route(
    (url) => url.pathname === '/api/espaco',
    async (rota) => {
      await simularSituacao(page, vazia)
      await rota.fulfill({ status: 204 })
    },
  )
  await page.goto('/arquivos')

  const botaoEscolher = page.getByRole('button', { name: 'Escolher arquivos' })
  await expect(botaoEscolher).toBeVisible()
  await irAte(page, botaoEscolher)
  const janela = page.waitForEvent('filechooser')
  await page.keyboard.press('Enter')
  await (await janela).setFiles(cinco()) // a janela de arquivos é do sistema, não da página

  await simularSituacao(page, comDados)
  await irAte(page, enviar(page))
  await page.keyboard.press('Space')
  await expect(page.getByText('Arquivos aceitos. Os dados foram gravados.')).toBeVisible()

  await irAte(page, page.getByRole('button', { name: 'Apagar meus dados' }))
  await page.keyboard.press('Enter')
  await expect(page.getByRole('button', { name: 'Cancelar' })).toBeFocused()
  await irAte(page, page.getByRole('button', { name: 'Sim, apagar tudo' }), 'Shift+Tab')
  await page.keyboard.press('Enter')
  await expect(page.getByText('Seus dados foram apagados.')).toBeVisible()
})

test.describe('tela de 360px', () => {
  test.use({ viewport: { width: 360, height: 720 } })

  test('o menu abre e fecha', async ({ page }) => {
    await simularSituacao(page, vazia)
    await page.goto('/arquivos')
    const link = page.getByRole('link', { name: 'Parâmetros' })
    await expect(link).toBeHidden()

    await page.getByRole('button', { name: 'Menu', exact: true }).click()
    await expect(link).toBeVisible()
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
    await page.getByRole('button', { name: 'Fechar menu' }).click()
    await expect(link).toBeHidden()

    await page.getByRole('button', { name: 'Menu', exact: true }).click()
    await link.click()
    await expect(page).toHaveURL('/parametros')
    await expect(link).toBeHidden()
  })

  test('não rola para o lado na seleção nem nos erros', async ({ page }) => {
    const relatorio: ArquivoComErros[] = [
      {
        arquivo: 'vendas_diarias.csv',
        situacao: 'com_erro',
        quantidade_erros: 1,
        erros_omitidos: 0,
        erros: [
          {
            linha: 2,
            campo: 'unidades_vendidas',
            motivo: 'número inválido em unidades_vendidas',
            como_corrigir: 'Use um número inteiro, sem ponto de milhar e sem letras.',
          },
        ],
      },
    ]
    await simularSituacao(page, vazia)
    await simularEnvio(page, 422, erroApi('arquivos_invalidos', relatorio))
    await page.goto('/arquivos')
    await escolher(page, cinco())
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)

    await enviar(page).click()
    await expect(page.getByText('Nada foi gravado.')).toBeVisible()
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
  })

  test('não rola para o lado com dados nem na confirmação de apagar', async ({ page }) => {
    await simularSituacao(page, comDados)
    await page.goto('/arquivos')
    await page.getByText('Ajustes automáticos (1)').click()
    await page.getByRole('button', { name: 'Apagar meus dados' }).click()
    await expect(page.getByRole('button', { name: 'Sim, apagar tudo' })).toBeVisible()
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
  })
})
