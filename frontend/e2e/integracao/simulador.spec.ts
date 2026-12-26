import { carregarDados, expect, test } from '../apoio/integracao'
import { adicionarCampanha, campo, preencher, salvar } from '../apoio/parametros'
import type { Page } from '@playwright/test'
import type { ComprasSugeridas, ParametrosResposta, Simulador } from '../../src/tipos/api'

const reais = (v: number) =>
  new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })
    .format(v)
    .replace(/\s/g, ' ')

const naApi = async <T>(page: Page, caminho: string): Promise<T> =>
  (await page.request.get(caminho)).json()

async function conferirCenarios(page: Page, s: Simulador) {
  const emUso = s.cenarios.find((c) => c.em_uso)!
  const igual = (a: object, b: object) => JSON.stringify(a) === JSON.stringify(b)
  const esperados = s.cenarios.filter((c) => c.em_uso || !igual(c.niveis, emUso.niveis))
  const linhas = page.locator('tbody tr')
  await expect(linhas).toHaveCount(esperados.length, { timeout: 30_000 })
  for (const [i, c] of esperados.entries()) {
    const celulas = linhas.nth(i).getByRole('cell')
    await expect(celulas.nth(1)).toHaveText(reais(c.total.capital))
    await expect(celulas.nth(2)).toHaveText(reais(c.total.custo_anual))
    await expect(celulas.nth(3)).toHaveText(reais(c.total.margem_perdida_ano))
    const ganho = c.total.ganho_liquido
    await expect(celulas.nth(4)).toHaveText(
      c.id === s.referencia
        ? 'Base da comparação'
        : ganho > -0.005
          ? reais(Math.abs(ganho) < 0.005 ? 0 : ganho)
          : `${reais(-ganho)} a menos`,
    )
    await expect(linhas.nth(i).getByText('Em uso', { exact: true })).toHaveCount(c.em_uso ? 1 : 0)
  }
}

test('cenários da API; aplicar um nível muda só nivel_servico e recalcula Compras', async ({
  page,
  csvs,
}) => {
  await carregarDados(page, csvs)
  await page.getByRole('link', { name: 'Definir parâmetros' }).click()
  // Valores com casas decimais e uma campanha: nada disso pode mudar ao aplicar.
  await preencher(page, {
    'Orçamento de 90 dias': '250.000,55',
    'Custo de capital': '12,35',
    Armazenagem: '0,07',
  })
  await adicionarCampanha(page, 1, 'Campanha fictícia', '2026-11-20', '2026-11-30')
  await salvar(page).click()
  await expect(page.getByText('Parâmetros salvos.')).toBeVisible()

  const antes = await naApi<ParametrosResposta>(page, '/api/parametros')
  const comprasAntes = await naApi<ComprasSugeridas>(page, '/api/compras-sugeridas')

  await page.getByRole('link', { name: 'Simulador', exact: true }).click()
  await conferirCenarios(page, await naApi<Simulador>(page, '/api/simulador'))

  const botao = page.locator('tbody').getByRole('button', { name: /9\d% para todos$/ }).last()
  const nome = (await botao.getAttribute('aria-label'))!.replace('Usar este nível: ', '')
  const nivel = Number(nome.match(/^(\d+)%/)![1]) / 100
  await botao.click()
  await page.getByRole('button', { name: 'Aplicar e recalcular' }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Nível salvo' })).toContainText(`Nível salvo: ${nome}.`, { timeout: 30_000 })

  const depois = await naApi<ParametrosResposta>(page, '/api/parametros')
  expect(depois).toStrictEqual({ ...antes, nivel_servico: { A: nivel, B: nivel, C: nivel } })

  const nova = await naApi<Simulador>(page, '/api/simulador')
  await conferirCenarios(page, nova)
  await expect(page.locator('tbody tr').filter({ hasText: 'Em uso' })).toContainText(nome)

  const comprasDepois = await naApi<ComprasSugeridas>(page, '/api/compras-sugeridas')
  expect(comprasDepois.totais.necessidade_total).not.toBe(comprasAntes.totais.necessidade_total)
  await page.getByRole('link', { name: 'Ver as compras' }).click()
  const { totais } = comprasDepois
  await expect(page.getByRole('main')).toContainText(
    `As compras sugeridas usam ${reais(totais.valor_usado)} do orçamento de ${reais(totais.orcamento!)}.`,
    { timeout: 30_000 },
  )

  await page.getByRole('link', { name: 'Parâmetros', exact: true }).click()
  for (const classe of ['A', 'B', 'C']) {
    await expect(campo(page, `Classe ${classe}`)).toHaveValue(String(nivel * 100))
  }
})
