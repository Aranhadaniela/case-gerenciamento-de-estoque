import { falta, periodoPedido, ROTA_RUPTURAS, rupturas, simularRupturas } from '../apoio/ruptura'
import {
  comDados,
  erroApi,
  expect,
  simularParametros,
  simularSituacao,
  test,
  vazia,
} from '../apoio/simular'
import { ficha, simularFicha } from '../apoio/sku'
import { irAte, sobraLateral } from '../apoio/tela'
import type { Page } from '@playwright/test'

test.beforeEach(async ({ page }) => {
  await simularSituacao(page, { ...comDados, tem_parametros: true })
})

const perda = (page: Page) => page.getByRole('region', { name: 'Receita perdida estimada' })
const linhas = (page: Page) => page.locator('tbody tr')
const botao = (page: Page, nome: string) => page.getByRole('button', { name: nome })
const NOVENTA = 'Últimos 90 dias'
const TUDO = 'Todo o histórico'
const NAO = 'não foi possível calcular'

test('topo com os totais da API, colunas e a ordem que veio', async ({ page }) => {
  const pedidos = await simularRupturas(page, [
    falta({ sku: 'Z', descricao: 'Maior' }),
    falta({ sku: 'A', descricao: 'Meio', receita_perdida: 500 }),
    falta({ sku: 'M', descricao: 'Menor', receita_perdida: 10 }),
  ])
  await page.goto('/ruptura')
  await expect(page.getByRole('main')).toContainText(
    'Ruptura é quando o estoque zera e o produto deixa de ser vendido.',
  )
  await expect(botao(page, NOVENTA)).toHaveAttribute('aria-pressed', 'true')
  await expect(botao(page, TUDO)).toHaveAttribute('aria-pressed', 'false')
  await expect(perda(page)).toContainText(/R\$\s5\.555,55/)
  await expect(perda(page)).toContainText(/lucro que deixou de entrar\):\s*R\$\s2\.222,22/)
  await expect(perda(page)).toContainText('3 produtos ficaram em falta, somando 37 dias.')
  await expect(page.getByRole('columnheader')).toHaveText([
    'Produto',
    'Dias em falta',
    'Unidades não vendidas',
    'Receita perdida (estimativa)',
  ])
  await expect(linhas(page)).toContainText(['Maior', 'Meio', 'Menor'])
  await expect(linhas(page).nth(0).getByRole('cell')).toHaveText([
    /Maior\s*Z · Fornecedor F01/,
    '6',
    'cerca de 25',
    /R\$\s1\.230,00/,
  ])
  await expect(linhas(page).locator('.alerta')).toHaveCount(0)
  expect(pedidos).toEqual(['90d'])
})

test('um produto e um dia, no singular; campanha e margem negativa', async ({ page }) => {
  await simularRupturas(
    page,
    [falta({ dias_ruptura: 1, dias_em_campanha: 1, margem_unitaria_negativa: true })],
    (r) => (r.totais.dias_ruptura = 1),
  )
  await page.goto('/ruptura')
  await expect(perda(page)).toContainText('1 produto ficou em falta, por 1 dia.')
  await expect(linhas(page)).toContainText('1 dia foi em campanha. A perda real pode ser maior.')
  await expect(linhas(page)).toContainText('Este produto é vendido abaixo do custo.')
})

test('campanha no plural e unidades: menos de 1, zero e arredondadas', async ({ page }) => {
  await simularRupturas(page, [
    falta({ sku: 'A', unidades_perdidas: 0.4, dias_em_campanha: 3 }),
    falta({ sku: 'B', unidades_perdidas: 0 }),
    falta({ sku: 'C', unidades_perdidas: 1.4 }),
  ])
  await page.goto('/ruptura')
  await expect(linhas(page).nth(0)).toContainText('3 dias foram em campanha.')
  for (const [i, texto] of ['menos de 1', '0', 'cerca de 1'].entries()) {
    await expect(linhas(page).nth(i).getByRole('cell').nth(2)).toHaveText(texto)
  }
})

test('todos os dias sem estimativa: nunca parece perda zero', async ({ page }) => {
  const sem = { dias_sem_estimativa: 6, unidades_perdidas: 0, receita_perdida: 0, margem_perdida: 0 }
  await simularRupturas(page, [falta(sem)], (r) =>
    Object.assign(r.totais, { dias_ruptura: 6, ...sem }),
  )
  await page.goto('/ruptura')
  await expect(perda(page).locator('.destaque')).toHaveText(NAO)
  await expect(perda(page)).toContainText(`lucro que deixou de entrar): ${NAO}`)
  await expect(linhas(page).getByRole('cell').nth(2)).toHaveText(NAO)
  await expect(linhas(page).getByRole('cell').nth(3)).toHaveText(NAO)
  await expect(page.getByRole('main')).not.toContainText(/R\$\s0,00/)
  await expect(perda(page)).toContainText('Os 6 dias ficaram sem estimativa.')
  await expect(linhas(page)).toContainText('Os 6 dias ficaram sem estimativa.')
})

test('receita zero com um dia sem estimativa: não se sabe quanto foi', async ({ page }) => {
  const zero = { dias_sem_estimativa: 1, receita_perdida: 0, margem_perdida: 0 }
  await simularRupturas(page, [falta({ ...zero, unidades_perdidas: 0 })], (r) =>
    Object.assign(r.totais, { dias_ruptura: 6, ...zero }),
  )
  await page.goto('/ruptura')
  await expect(perda(page).locator('.destaque')).toHaveText(NAO)
  await expect(perda(page)).toContainText(`lucro que deixou de entrar): ${NAO}`)
  await expect(perda(page)).toContainText('1 dos 6 dias ficou sem estimativa.')
  await expect(perda(page)).not.toContainText('o valor não inclui')
  await expect(linhas(page).getByRole('cell').nth(2)).toHaveText(NAO)
  await expect(linhas(page).getByRole('cell').nth(3)).toHaveText(NAO)
  await expect(linhas(page)).toContainText('1 dos 6 dias ficou sem estimativa.')
})

test('parte sem estimativa: valor e aviso, no item e no topo', async ({ page }) => {
  await simularRupturas(
    page,
    [falta({ sku: 'A', dias_sem_estimativa: 2 }), falta({ sku: 'B', dias_sem_estimativa: 1 })],
    (r) => Object.assign(r.totais, { dias_ruptura: 12, dias_sem_estimativa: 3 }),
  )
  await page.goto('/ruptura')
  await expect(linhas(page).nth(0)).toContainText('2 dos 6 dias ficaram sem estimativa.')
  await expect(linhas(page).nth(0)).toContainText(/R\$\s1\.230,00/)
  await expect(linhas(page).nth(1)).toContainText('1 dos 6 dias ficou sem estimativa.')
  await expect(perda(page)).toContainText(
    '3 dos 12 dias ficaram sem estimativa: o valor não inclui esses dias.',
  )
  await expect(perda(page).locator('.destaque')).toContainText('5.555,55')
})

test('nenhuma ruptura: frase, sem tabela, botões continuam', async ({ page }) => {
  await simularRupturas(page, [])
  await page.goto('/ruptura')
  await expect(page.getByRole('main')).toContainText('Nenhum produto ficou em falta neste período.')
  await expect(page.getByRole('table')).toHaveCount(0)
  await expect(page.getByRole('main')).not.toContainText('R$')
  await botao(page, TUDO).click()
  await expect(botao(page, TUDO)).toHaveAttribute('aria-pressed', 'true')
  await expect(botao(page, NOVENTA)).toBeVisible()
})

test('"Como a estimativa é feita" começa recolhido', async ({ page }) => {
  await simularRupturas(page)
  await page.goto('/ruptura')
  const texto = page.getByText(/28 dias antes e depois/)
  await expect(texto).toBeHidden()
  await page.getByText('Como a estimativa é feita').click()
  await expect(texto).toBeVisible()
  await expect(page.locator('details')).toContainText('o valor pode ficar abaixo do real')
})

test('o período fica no endereço, e recarregar mantém', async ({ page }) => {
  const pedidos = await simularRupturas(page)
  await page.goto('/ruptura')
  await botao(page, TUDO).click()
  await expect(page).toHaveURL('/ruptura?periodo=historico')
  await expect(perda(page)).toContainText('7.777,77')
  await page.reload()
  await expect(botao(page, TUDO)).toHaveAttribute('aria-pressed', 'true')
  await botao(page, NOVENTA).click()
  await expect(page).toHaveURL('/ruptura')
  await expect(perda(page)).toContainText('5.555,55')
  expect(pedidos).toEqual(['90d', 'historico', 'historico', '90d'])
})

test('período inválido no endereço usa 90 dias', async ({ page }) => {
  const pedidos = await simularRupturas(page)
  await page.goto('/ruptura?periodo=abc')
  await expect(botao(page, NOVENTA)).toHaveAttribute('aria-pressed', 'true')
  await expect(perda(page)).toContainText('5.555,55')
  expect(pedidos).toEqual(['90d'])
})

test('menu "Falta de estoque" a partir do histórico volta a 90 dias', async ({ page }) => {
  await simularRupturas(page)
  await page.goto('/ruptura?periodo=historico')
  await expect(perda(page)).toContainText('7.777,77')
  await page.getByRole('link', { name: 'Falta de estoque', exact: true }).click()
  await expect(perda(page)).toContainText('5.555,55')
})

test('troca rápida: calculando sem números antigos; resposta atrasada não entra', async ({
  page,
}) => {
  let liberar = () => {}
  const espera = new Promise<void>((ok) => (liberar = ok))
  await page.route(ROTA_RUPTURAS, async (rota) => {
    const periodo = periodoPedido(rota)
    if (periodo === 'historico') await espera
    await rota.fulfill({ json: rupturas([falta()], () => {}, periodo) }).catch(() => {})
  })
  await page.goto('/ruptura')
  await expect(perda(page)).toContainText('5.555,55')
  await botao(page, TUDO).click()
  await expect(page.getByText('Calculando...')).toBeVisible()
  await expect(page.getByRole('main')).not.toContainText('R$')
  await expect(page.getByRole('table')).toHaveCount(0)
  await botao(page, NOVENTA).click()
  await expect(perda(page)).toContainText('5.555,55')
  liberar()
  await page.waitForTimeout(300)
  await expect(perda(page)).toContainText('5.555,55')
  await expect(page.getByText('Calculando...')).toBeHidden()
})

test('erro ao trocar de período: não mostra o anterior, e dá para tentar de novo', async ({
  page,
}) => {
  let ligada = false
  await page.route(ROTA_RUPTURAS, (rota) => {
    const periodo = periodoPedido(rota)
    if (periodo === 'historico' && !ligada) {
      return rota.fulfill({ status: 500, json: erroApi('erro_interno') })
    }
    return rota.fulfill({ json: rupturas([falta()], () => {}, periodo) })
  })
  await page.goto('/ruptura')
  await botao(page, TUDO).click()
  await expect(page.getByRole('alert')).toContainText('Mensagem da API (erro_interno).')
  await expect(page.getByRole('main')).not.toContainText('R$')
  ligada = true
  await botao(page, 'Tentar de novo').click()
  await expect(perda(page)).toContainText('7.777,77')
})

test('mais de 50, e a ficha volta ao mesmo período e às mesmas linhas', async ({ page }) => {
  const muitos = Array.from({ length: 120 }, (_, i) =>
    falta({ sku: `S${String(i).padStart(3, '0')}`, descricao: `Item ${i}` }),
  )
  await simularRupturas(page, muitos)
  await simularFicha(page, ficha((d) => (d.cadastro.sku = 'S070')))
  await page.goto('/ruptura?periodo=historico')
  await expect(linhas(page)).toHaveCount(50)
  await botao(page, 'Mostrar mais').click()
  await expect(linhas(page)).toHaveCount(100)
  await expect(linhas(page).nth(50)).toBeFocused()

  await page.getByRole('link', { name: 'Item 70', exact: true }).click()
  await expect(page.getByRole('link', { name: 'Falta de estoque', exact: true })).toHaveAttribute(
    'aria-current',
    'true',
  )
  // O gráfico abre no período da Ruptura; trocar na ficha não muda o da volta.
  await expect(botao(page, TUDO)).toHaveAttribute('aria-pressed', 'true')
  await botao(page, NOVENTA).click()
  await expect(botao(page, NOVENTA)).toHaveAttribute('aria-pressed', 'true')
  await page.reload()
  await page.getByRole('link', { name: 'Voltar para Falta de estoque' }).click()
  await expect(page).toHaveURL('/ruptura?historico=100&periodo=historico')
  await expect(botao(page, TUDO)).toHaveAttribute('aria-pressed', 'true')
  await expect(linhas(page)).toHaveCount(100)
})

for (const [codigo, destino, situacao] of [
  ['dados_nao_carregados', '/arquivos', vazia],
  ['parametros_ausentes', '/parametros', comDados],
] as const) {
  test(`409 ${codigo}: leva para ${destino}`, async ({ page }) => {
    await simularParametros(page)
    await page.route(ROTA_RUPTURAS, async (rota) => {
      await simularSituacao(page, situacao)
      await rota.fulfill({ status: 409, json: erroApi(codigo) })
    })
    await page.goto('/ruptura')
    await expect(page).toHaveURL(destino)
  })
}

test('409 parametros_fora_dos_limites: fica e oferece corrigir', async ({ page }) => {
  await page.route(ROTA_RUPTURAS, (rota) =>
    rota.fulfill({ status: 409, json: erroApi('parametros_fora_dos_limites') }),
  )
  await page.goto('/ruptura')
  await expect(page.getByRole('link', { name: 'Corrigir parâmetros' })).toBeVisible()
  await expect(botao(page, TUDO)).toBeVisible()
})

for (const { nome, status, mensagem } of [
  { nome: '500', status: 500, mensagem: 'Mensagem da API (erro_interno).' },
  { nome: 'API desligada', status: 0, mensagem: 'Não foi possível falar com o servidor.' },
]) {
  test(`${nome}: mensagem e "Tentar de novo"`, async ({ page }) => {
    let ligada = false
    await page.route(ROTA_RUPTURAS, (rota) => {
      if (ligada) return rota.fulfill({ json: rupturas() })
      return status ? rota.fulfill({ status, json: erroApi('erro_interno') }) : rota.abort()
    })
    await page.goto('/ruptura')
    await expect(page.getByRole('alert')).toContainText(mensagem)
    ligada = true
    await botao(page, 'Tentar de novo').click()
    await expect(perda(page)).toBeVisible()
  })
}

test('tudo pelo teclado', async ({ page }) => {
  await simularRupturas(page)
  await simularFicha(page)
  await page.goto('/ruptura')
  await expect(perda(page)).toBeVisible()
  await irAte(page, botao(page, TUDO))
  await page.keyboard.press('Enter')
  await expect(botao(page, TUDO)).toBeFocused()
  await expect(perda(page)).toContainText('7.777,77')
  await irAte(page, page.locator('summary'))
  await page.keyboard.press('Enter')
  await expect(page.getByText(/28 dias antes/)).toBeVisible()
  await irAte(page, page.getByRole('link', { name: 'Produto fictício' }))
  await page.keyboard.press('Enter')
  await expect(page.getByRole('link', { name: 'Voltar para Falta de estoque' })).toBeVisible()
})

test.describe('tela de 360px', () => {
  test.use({ viewport: { width: 360, height: 720 } })

  test('cada item vira um bloco, sem rolar para o lado', async ({ page }) => {
    await simularRupturas(
      page,
      [
        falta({
          sku: 'S'.repeat(64),
          descricao: 'D'.repeat(120),
          dias_ruptura: 3650,
          dias_sem_estimativa: 100,
          dias_em_campanha: 200,
          unidades_perdidas: 2147483647,
          receita_perdida: 9_999_999_999.99,
          margem_unitaria_negativa: true,
        }),
      ],
      (r) => (r.totais.receita_perdida = 9_999_999_999.99),
    )
    await page.goto('/ruptura')
    await expect(linhas(page)).toHaveCSS('display', 'block')
    await page.getByText('Como a estimativa é feita').click()
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
  })
})

test('da Ruptura em 90 dias, a ficha abre em 90; trocar não muda a volta', async ({ page }) => {
  await simularRupturas(page)
  await simularFicha(page)
  await page.goto('/ruptura')
  await page.getByRole('link', { name: 'Produto fictício' }).click()
  await expect(botao(page, NOVENTA)).toHaveAttribute('aria-pressed', 'true')
  await botao(page, TUDO).click()
  await expect(botao(page, TUDO)).toHaveAttribute('aria-pressed', 'true')
  await page.getByRole('link', { name: 'Voltar para Falta de estoque' }).click()
  await expect(page).toHaveURL('/ruptura')
  await expect(botao(page, NOVENTA)).toHaveAttribute('aria-pressed', 'true')
})
