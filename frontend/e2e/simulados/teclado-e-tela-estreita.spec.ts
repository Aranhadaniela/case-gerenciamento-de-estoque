import type { ArquivoComErros } from '../../src/tipos/api'
import {
  carga,
  cinco,
  comDados,
  erroApi,
  expect,
  simularEnvio,
  simularParametros,
  simularSituacao,
  test,
  vazia,
} from '../apoio/simular'
import { enviar, escolher, irAte, sobraLateral } from '../apoio/tela'
import type { Page } from '@playwright/test'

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

/** Arquivos com o conteúdo esticado, para a página ter o que rolar. */
async function abrirPaginaLonga(page: Page) {
  await simularSituacao(page, { ...comDados, tem_parametros: true })
  await page.goto('/arquivos')
  await expect(page.getByRole('button', { name: 'Substituir arquivos' })).toBeVisible()
  await page.addStyleTag({ content: 'main { min-height: 4000px; }' })
}

const rolarAteOFim = async (page: Page) => {
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight))
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBeGreaterThan(2000)
}

const linksDoMenu = (page: Page) => page.getByRole('navigation', { name: 'Principal' }).getByRole('link')

test('computador: o menu continua visível ao rolar uma página longa', async ({ page }) => {
  await abrirPaginaLonga(page)
  await rolarAteOFim(page)
  await expect(linksDoMenu(page)).toHaveCount(8)
  for (const link of await linksDoMenu(page).all()) await expect(link).toBeInViewport({ ratio: 1 })
})

test.describe('janela baixa', () => {
  test.use({ viewport: { width: 1000, height: 300 } })

  test('o menu tem rolagem própria até o último link', async ({ page }) => {
    await abrirPaginaLonga(page)
    await rolarAteOFim(page)
    const antes = await page.evaluate(() => window.scrollY)
    const ultimo = linksDoMenu(page).last()
    await expect(ultimo).not.toBeInViewport()
    await linksDoMenu(page).first().hover()
    await page.mouse.wheel(0, 1000)
    await expect(ultimo).toBeInViewport({ ratio: 1 })
    expect(await page.evaluate(() => window.scrollY)).toBe(antes)
  })
})

test.describe('tela de 360px', () => {
  test.use({ viewport: { width: 360, height: 720 } })

  test('o menu abre e fecha', async ({ page }) => {
    await simularSituacao(page, vazia)
    await simularParametros(page)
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
