import { readFileSync } from 'node:fs'
import { carregarDados, expect, test } from '../apoio/integracao'
import { campo, preencher, salvar } from '../apoio/parametros'
import type { Page } from '@playwright/test'
import type { ComprasSugeridas } from '../../src/tipos/api'

// Formatação própria do teste, para não conferir o app com o código dele.
const reais = (v: number) =>
  new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })
    .format(v)
    .replace(/\s/g, ' ')
const data = (iso: string) => iso.split('-').reverse().join('/')

const naApi = async (page: Page): Promise<ComprasSugeridas> =>
  (await page.request.get('/api/compras-sugeridas')).json()

async function abrirCompras(page: Page) {
  await page.getByRole('link', { name: 'Compras', exact: true }).click()
  await expect(page.getByRole('tablist')).toBeVisible({ timeout: 30_000 })
}

async function conferirComApi(page: Page): Promise<ComprasSugeridas> {
  const c = await naApi(page)
  const { totais } = c
  await expect(page.getByRole('main')).toContainText(
    `As compras sugeridas usam ${reais(totais.valor_usado)} do orçamento de ${reais(totais.orcamento!)}. Sobram ${reais(totais.saldo!)}.`,
  )
  let conferidas = 0
  const grupos = [
    ['agora', 'Pedir agora'],
    ['proximas', 'Próximas'],
    ['fora_do_orcamento', 'Fora do orçamento'],
  ] as const
  for (const [id, nome] of grupos) {
    const { sugestoes: quantas, valor } = totais.grupos[id]
    const aba = page.getByRole('tab', { name: `${nome} (${quantas})`, exact: true })
    await aba.click()
    const painel = page.getByRole('tabpanel')
    await expect(painel).toContainText(`Valor total: ${reais(valor)}.`)
    // Abre tudo, para conferir a contagem inteira e linhas em qualquer posição.
    const mais = painel.getByRole('button', { name: 'Mostrar mais' })
    while (await mais.isVisible()) await mais.click()
    const agrupada = id === 'fora_do_orcamento'
    const itens = agrupada ? painel.getByRole('listitem') : painel.locator('tbody tr')
    await expect(itens).toHaveCount(quantas)
    const doGrupo = c.sugestoes.filter((s) => s.grupo === id)
    expect(doGrupo).toHaveLength(quantas)
    conferidas += Math.min(quantas, 5)
    for (const s of doGrupo.slice(0, 5)) {
      // Agrupada, o código está no bloco do produto, não em cada compra.
      const escopo = agrupada
        ? painel.locator('.produto').filter({ hasText: s.sku }).getByRole('listitem')
        : itens.filter({ hasText: s.sku })
      const linha = escopo
        .filter({ hasText: data(s.data_limite) })
        .filter({ hasText: reais(s.valor) })
      await expect(linha.first()).toContainText(data(s.chegada_prevista))
      await expect(linha.first()).toContainText(`${s.quantidade_unidades.toLocaleString('pt-BR')} un`)
    }
  }
  expect(conferidas).toBeGreaterThan(0)
  return c
}

test('totais, abas e linhas são os da API; menos orçamento muda a lista; a planilha baixa', async ({
  page,
  csvs,
}) => {
  await carregarDados(page, csvs)
  await page.getByRole('link', { name: 'Definir parâmetros' }).click()
  await preencher(page)
  await salvar(page).click()
  await expect(page.getByText('Parâmetros salvos.')).toBeVisible()

  await abrirCompras(page)
  const antes = await conferirComApi(page)
  expect(antes.sugestoes.length).toBeGreaterThan(0)

  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Baixar planilha' }).click()
  const arquivo = await download
  expect(arquivo.suggestedFilename()).toBe(`plano_de_compras_${antes.data_referencia}.xlsx`)
  const conteudo = readFileSync(await arquivo.path())
  expect(conteudo.length).toBeGreaterThan(1000)
  expect(conteudo.subarray(0, 2).toString()).toBe('PK') // um .xlsx é um zip

  await page.getByRole('link', { name: 'Parâmetros', exact: true }).click()
  await campo(page, 'Orçamento de 90 dias').fill('100')
  await salvar(page).click()
  await expect(page.getByText('Parâmetros salvos.')).toBeVisible()
  await abrirCompras(page)
  const depois = await conferirComApi(page)
  expect(depois.totais.grupos.fora_do_orcamento.sugestoes).toBeGreaterThan(
    antes.totais.grupos.fora_do_orcamento.sugestoes,
  )
})
