// O que ajuda quem usa pela primeira vez: barra, passos, "?" e telas estreitas.
import { arquivo, cinco, comDados, expect, gravados, simularParametros, simularSituacao, test, vazia } from '../apoio/simular'
import { enviar, escolher, item, sobraLateral } from '../apoio/tela'
import { simularVisao } from '../apoio/visao'
import type { Page } from '@playwright/test'

const barra = (page: Page) => page.getByRole('progressbar')
const passos = (page: Page) => page.getByRole('list', { name: 'Primeiros passos' }).getByRole('listitem')

async function conferirBarra(page: Page, n: number) {
  await expect(barra(page)).toHaveAccessibleName(`${n} de 5 arquivos escolhidos`)
  await expect(barra(page)).toHaveJSProperty('value', n)
  await expect(barra(page)).toHaveJSProperty('max', 5)
}

test('a barra enche de 0 a 5 e o aviso diz quantos faltam', async ({ page }) => {
  await simularSituacao(page, vazia)
  await page.goto('/arquivos')
  await conferirBarra(page, 0)
  await expect(page.getByText('Faltam 5 arquivos para enviar.')).toBeVisible()

  for (const [i, a] of cinco().entries()) {
    await escolher(page, a)
    await conferirBarra(page, i + 1)
    if (i === 3) await expect(page.getByText('Falta 1 arquivo para enviar.')).toBeVisible()
  }
  await expect(page.getByText(/para enviar\.$/)).toBeHidden()
  await expect(enviar(page)).toBeEnabled()
})

test('trocar ou remover um arquivo não perde os outros', async ({ page }) => {
  await simularSituacao(page, vazia)
  await page.goto('/arquivos')
  await escolher(page, cinco().slice(0, 3))
  const outros = async () => {
    for (const a of cinco().slice(1, 3)) await expect(item(page, a.name)).toContainText('Selecionado')
  }
  const primeiro = cinco()[0]!.name

  await escolher(page, arquivo(primeiro), `Trocar ${primeiro}`)
  await conferirBarra(page, 3)
  await outros()

  // Nome errado: avisa e mantém o que estava.
  await escolher(page, arquivo('outro.csv'), `Trocar ${primeiro}`)
  await expect(page.getByText(`Aqui vai ${primeiro}. Você escolheu “outro.csv”.`)).toBeVisible()
  await expect(item(page, primeiro)).toContainText('Selecionado')
  await conferirBarra(page, 3)

  await page.getByRole('button', { name: `Remover ${primeiro}` }).click()
  await conferirBarra(page, 2)
  await expect(item(page, primeiro)).toContainText('Falta enviar')
  await outros()
})

test('"Ver colunas" começa recolhido', async ({ page }) => {
  await simularSituacao(page, vazia)
  await page.goto('/arquivos')
  const colunas = item(page, 'compras.csv').getByText('po_id, fornecedor, sku')
  await expect(colunas).toBeHidden()
  await item(page, 'compras.csv').getByText('Ver colunas').click()
  await expect(colunas).toBeVisible()
})

test('"Ver colunas" mostra os formatos aceitos, e há os arquivos de exemplo', async ({ page }) => {
  await simularSituacao(page, vazia)
  await page.goto('/arquivos')
  const formatos = (nome: string) => page.getByRole('list', { name: `Formatos de ${nome}` })
  for (const resumo of await page.getByText('Ver colunas').all()) await resumo.click()
  await expect(formatos('skus.csv')).toContainText('"ativo" ou "descontinuado"')
  await expect(formatos('skus.csv')).toContainText('ponto nos decimais')
  await expect(formatos('compras.csv')).toContainText('AAAA-MM-DD')
  await expect(formatos('compras.csv')).toContainText('"un" ou "cx 12 un"')
  await expect(formatos('fornecedores.csv')).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Baixar arquivos de exemplo' })).toHaveAttribute(
    'href',
    '/api/dados/exemplo',
  )
})

test('passos: aparecem até haver dados e parâmetros', async ({ page }) => {
  await simularSituacao(page, vazia)
  await page.goto('/arquivos')
  await expect(passos(page)).toHaveText([
    /1 Arquivos\s*você está aqui/,
    /2 Parâmetros\s*falta/,
    /3 Ver resultados\s*falta/,
  ])
  await simularSituacao(page, comDados)
  await simularParametros(page)
  await page.goto('/parametros')
  await expect(passos(page)).toHaveText([/Arquivos\s*feito/, /Parâmetros\s*você está aqui/, /falta/])

  await simularSituacao(page, { ...comDados, tem_parametros: true })
  await page.goto('/parametros')
  await expect(page.getByRole('button', { name: 'Salvar parâmetros' })).toBeVisible()
  await expect(passos(page)).toHaveCount(0)
})

for (const tecla of ['Enter', 'Space']) {
  test(`ajuda "?" pelo teclado (${tecla}); Esc fecha e mantém o foco`, async ({ page }) => {
    await simularSituacao(page, { ...comDados, tem_parametros: true })
    await simularVisao(page)
    await page.goto('/')
    for (const [termo, texto] of [
      ['capital parado', 'Dinheiro em produtos descontinuados'],
      ['nível de serviço', 'Chance de não faltar produto até a próxima entrega.'],
      ['ruptura', 'O produto zerou e não pôde ser vendido.'],
    ] as const) {
      const botao = page.getByRole('button', { name: `O que é ${termo}?` })
      await expect(botao).toHaveAttribute('aria-expanded', 'false')
      await expect(page.getByText(texto)).toBeHidden()
      await botao.focus()
      await page.keyboard.press(tecla)
      await expect(botao).toHaveAttribute('aria-expanded', 'true')
      await expect(page.getByText(texto)).toBeVisible()
      await page.keyboard.press('Escape')
      await expect(page.getByText(texto)).toBeHidden()
      await expect(botao).toBeFocused()
    }
  })
}

test.describe('tela de 360px', () => {
  test.use({ viewport: { width: 360, height: 740 } })

  test('arquivos, com as colunas abertas, não rolam para o lado', async ({ page }) => {
    await simularSituacao(page, vazia)
    await page.goto('/arquivos')
    await escolher(page, cinco().slice(0, 3))
    for (const resumo of await page.getByText('Ver colunas').all()) await resumo.click()
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
  })

  test('visão geral, com as ajudas abertas, não rola para o lado', async ({ page }) => {
    await simularSituacao(page, { ...comDados, tem_parametros: true })
    await simularVisao(page)
    await page.goto('/')
    for (const botao of await page.getByRole('button', { name: /^O que é/ }).all()) await botao.click()
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
  })

  test('parâmetros não rolam para o lado', async ({ page }) => {
    await simularSituacao(page, comDados)
    await simularParametros(page, gravados())
    await page.goto('/parametros')
    await expect(page.getByRole('button', { name: 'Salvar parâmetros' })).toBeVisible()
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
  })
})
