import { resumoDaSerie, serieDoGrafico } from '../../src/composables/serieDoGrafico'
import { compras, simularCompras, sugestao } from '../apoio/compras'
import {
  comDados,
  erroApi,
  expect,
  gravados,
  simularParametros,
  simularSituacao,
  test,
  vazia,
} from '../apoio/simular'
import { dia, ficha, rotaDaFicha, simularFicha } from '../apoio/sku'
import { irAte, sobraLateral } from '../apoio/tela'
import type { Page } from '@playwright/test'
import type { DetalheSku } from '../../src/tipos/api'

test.beforeEach(async ({ page }) => {
  await simularSituacao(page, { ...comDados, tem_parametros: true })
})

async function abrir(page: Page, mudar: (d: DetalheSku) => void = () => {}) {
  await simularFicha(page, ficha(mudar))
  await page.goto('/skus/SKU-001')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Produto fictício')
}

const situacao = (page: Page) => page.getByRole('region', { name: 'Situação do estoque' })
const sugestoes = (page: Page) => page.getByRole('region', { name: 'Sugestões de compra' })
const grafico = (page: Page) => page.getByRole('region', { name: 'Estoque por dia' })
const conta = (page: Page) => page.locator('details.cartao')
const linhas = (page: Page) => sugestoes(page).locator('tbody tr')
const recolhidas = (page: Page) => conta(page).locator('details')
const abrirConta = (page: Page) => page.getByText('Ver como a conta foi feita').click()
const botao = (page: Page, nome: string) => page.getByRole('button', { name: nome })

test('produto normal: topo, situação, menu marcado e sem sugestão', async ({ page }) => {
  await abrir(page)
  const main = page.getByRole('main')
  for (const texto of ['SKU-001', 'Marca X', 'Categoria Y', 'F01', 'Ativo']) {
    await expect(main).toContainText(texto)
  }
  await expect(situacao(page)).toContainText(
    '120 unidades em estoque, o bastante para cerca de 18 dias.',
  )
  await expect(situacao(page)).toContainText(/Ponto de pedido\s*92 un/)
  await expect(situacao(page)).toContainText(/Unidades em pedidos abertos\s*36/)
  await expect(situacao(page)).toContainText(/Capital em estoque\s*R\$\s1\.200,00/)
  await expect(situacao(page)).toContainText(/Última venda\s*30\/06\/2026/)
  await expect(situacao(page)).not.toContainText('parado')
  await expect(sugestoes(page)).toContainText('Nenhuma sugestão de compra para este produto.')
  await expect(page.getByRole('link', { name: 'Compras', exact: true })).toHaveAttribute(
    'aria-current',
    'true',
  )
  await expect(page.getByRole('navigation')).not.toContainText('Ficha')
})

test('parado: motivo e decisão registrada, só para leitura', async ({ page }) => {
  await abrir(page, (d) =>
    Object.assign(d.situacao_estoque, {
      situacao: 'parado',
      motivo_parado: 'cobertura_acima_do_limite',
      decisao: 'em_analise',
      observacao_decisao: 'Avaliar promoção',
    }),
  )
  await expect(situacao(page)).toContainText('O estoque dura mais que o limite que você definiu.')
  await expect(situacao(page)).toContainText('Decisão: em análise')
  await expect(situacao(page)).toContainText('Observação: Avaliar promoção')
  await expect(situacao(page)).toContainText('A decisão é tomada na tela Estoque parado.')
  await expect(situacao(page).locator('input, select, textarea, button')).toHaveCount(0)
})

test('descontinuado', async ({ page }) => {
  await abrir(page, (d) => {
    d.cadastro.status = 'descontinuado'
    Object.assign(d.situacao_estoque, {
      situacao: 'parado',
      motivo_parado: 'descontinuado_com_estoque',
      decisao: 'pendente',
      ponto_pedido: null,
    })
    Object.assign(d.calculo.ponto_pedido, {
      ponto_pedido: null,
      sem_ponto_porque: 'descontinuado',
    })
  })
  await expect(page.getByRole('main')).toContainText(/Status\s*Descontinuado/)
  await expect(situacao(page)).toContainText('Foi descontinuado e ainda tem estoque.')
  await expect(situacao(page)).toContainText(/Ponto de pedido\s*não foi possível calcular/)
  await expect(sugestoes(page)).toContainText('Produto descontinuado não recebe sugestão.')
  await abrirConta(page)
  await expect(conta(page)).toContainText('Produto descontinuado: não tem ponto de pedido.')
})

test('sem estoque', async ({ page }) => {
  await abrir(page, (d) =>
    Object.assign(d.situacao_estoque, { estoque_atual: 0, capital: 0, situacao: 'sem_estoque' }),
  )
  await expect(situacao(page)).toContainText('Sem estoque.')
  await expect(situacao(page)).toContainText(/Capital em estoque\s*R\$\s0,00/)
})

test('sem leitura e sem venda: null nunca vira zero', async ({ page }) => {
  await abrir(page, (d) => {
    Object.assign(d.situacao_estoque, {
      estoque_atual: null,
      capital: 0, // a API manda 0 quando não há leitura
      cobertura_dias: null,
      ponto_pedido: null,
      posicao: null,
      ultima_venda: null,
    })
  })
  await expect(situacao(page)).toContainText('Estoque atual: não foi possível calcular.')
  await expect(situacao(page)).toContainText(/Capital em estoque\s*não foi possível calcular/)
  await expect(situacao(page)).toContainText(/Última venda\s*nenhuma venda registrada/)
  await expect(situacao(page)).not.toContainText(/R\$\s0,00/)
})

const comSugestoes = (datas: string[]) => (d: DetalheSku) => {
  const base = {
    ...sugestao(),
    conta: {
      posicao: 40,
      ponto_pedido_do_dia: 91,
      lead_time_dias: 10,
      revisao_dias: 14,
      demanda_lead_time: 66.5,
      demanda_lead_time_mais_revisao: 159.6,
      estoque_seguranca: 24.62,
      quantidade_antes_do_arredondamento: 144.22,
      lote: 12,
      pedido_minimo: 1,
      unidade_compra: 'cx 12 un',
      quantidade_depois_do_arredondamento: 156,
    },
  }
  d.sugestoes_compra = datas.map((data_limite) => ({ ...base, data_limite }))
}

test('sugestões em tabela: situação junta grupo e motivo, alertas à mostra', async ({ page }) => {
  await abrir(page, (d) => {
    comSugestoes(['2026-08-01', '2026-07-01'])(d)
    Object.assign(d.sugestoes_compra[0]!, {
      grupo: 'fora_do_orcamento',
      motivo_orcamento: 'depende_da_compra_anterior',
      alertas: ['chegada_apos_fim_do_estoque', 'pouco_historico'],
      data_estoque_acaba: '2026-08-05',
    })
    Object.assign(d.sugestoes_compra[1]!, { quantidade_unidades: 156, caixas: 13 })
  })
  await expect(sugestoes(page).getByRole('columnheader')).toHaveText([
    'Pedir até',
    'Chegada prevista',
    'Quantidade',
    'Valor',
    'Situação',
  ])
  // Por data, mesmo que a API mande em outra ordem.
  await expect(linhas(page).nth(0).getByRole('cell')).toHaveText([
    '01/07/2026',
    '11/07/2026',
    '156 un (13 caixas)',
    /R\$\s1\.500,00/,
    'Pedir agora',
  ])
  const situacao2 = linhas(page).nth(1).getByRole('cell').nth(4)
  await expect(situacao2).toContainText('Fora do orçamento: depende da compra anterior')
  await expect(situacao2).toContainText('Chega depois que o estoque acaba, em 05/08/2026.')
  await expect(situacao2).toContainText('Pouco histórico de vendas.')
})

for (const quantas of [1, 3]) {
  test(`${quantas} sugestões: todas à mostra, sem botão`, async ({ page }) => {
    await abrir(page, comSugestoes(Array.from({ length: quantas }, (_, i) => `2026-07-0${i + 1}`)))
    await expect(linhas(page)).toHaveCount(quantas)
    await expect(botao(page, 'Mostrar todas')).toHaveCount(0)
  })
}

test('5 sugestões: as 3 primeiras por data e "Mostrar todas (5)"', async ({ page }) => {
  await abrir(page, comSugestoes([5, 1, 4, 2, 3].map((n) => `2026-07-0${n}`)))
  await expect(linhas(page)).toContainText(['01/07/2026', '02/07/2026', '03/07/2026'])
  await botao(page, 'Mostrar todas (5)').click()
  await expect(linhas(page)).toHaveCount(5)
  await expect(linhas(page).nth(3)).toBeFocused()
  await expect(botao(page, 'Mostrar todas')).toHaveCount(0)
})

test('conta da quantidade: só a primeira aberta, as outras recolhidas', async ({ page }) => {
  await abrir(page, comSugestoes(['2026-07-31', '2026-07-15']))
  await abrirConta(page)
  await expect(conta(page).getByRole('heading', { name: 'Quantidade sugerida' })).toBeVisible()
  await expect(conta(page).getByText('Para pedir até 15/07/2026: 156 unidades')).toBeVisible()
  await expect(conta(page).getByText('Necessidade antes de arredondar').first()).toBeVisible()
  await expect(recolhidas(page)).toHaveCount(1)
  await expect(recolhidas(page).locator('summary')).toHaveText(
    'Para pedir até 31/07/2026: 156 unidades',
  )
  await expect(recolhidas(page).locator('dl')).toBeHidden()
  await recolhidas(page).locator('summary').click()
  await expect(recolhidas(page)).toContainText(/Necessidade antes de arredondar\s*144,22/)
})

test('ordem da página e botão do período escuro', async ({ page }) => {
  await abrir(page)
  await expect(page.getByRole('main').getByRole('heading', { level: 2 })).toHaveText([
    'Situação do estoque',
    'Estoque por dia',
    'Sugestões de compra',
  ])
  await expect(botao(page, 'Últimos 90 dias')).toHaveCSS('background-color', 'rgb(28, 28, 28)')
  await expect(botao(page, 'Todo o histórico')).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)')
})

test('a conta começa recolhida e traz os passos em ordem', async ({ page }) => {
  await abrir(page)
  await expect(conta(page).getByRole('heading').first()).toBeHidden()
  await abrirConta(page)
  await expect(conta(page).getByRole('heading')).toHaveText([
    'Classe ABC',
    'Demanda por dia',
    'Prazo de entrega',
    'Estoque de segurança',
    'Ponto de pedido',
  ])
  await expect(conta(page)).toContainText(
    'Estoque de segurança: a reserva para atrasos e dias de venda acima do normal.',
  )
  await expect(conta(page)).toContainText('Venda média por dia: 6,65.')
  await expect(conta(page)).toContainText('Prazo médio, em dias: 10.')
  await expect(conta(page)).toContainText('Reserva, em unidades: 24,62.')
  await expect(conta(page)).toContainText('Ponto de pedido, em unidades: 91,12.')
  await expect(conta(page)).toContainText(/Nível de serviço \(chance de não faltar\)\s*98%/)
  await expect(conta(page)).not.toContainText(/Pouco histórico|vindo do fornecedor|Falta de dados/)
})

test('pouco histórico e prazo do fornecedor', async ({ page }) => {
  await abrir(page, (d) => {
    d.calculo.demanda.pouco_historico = true
    Object.assign(d.calculo.lead_time, {
      fonte: 'fornecedor',
      pedidos_sku: 2,
      lead_times_do_sku_dias: null,
    })
  })
  await abrirConta(page)
  await expect(conta(page)).toContainText('Pouco histórico: menos de 30 dias normais.')
  await expect(conta(page)).toContainText('Prazo vindo do fornecedor')
})

test('sem dados', async ({ page }) => {
  await abrir(page, (d) => {
    Object.assign(d.calculo.demanda, {
      sem_dados_demanda: true,
      demanda_diaria: null,
      desvio_demanda: null,
      unidades_nos_dias_validos: null,
      dias_validos: 0,
    })
    Object.assign(d.calculo.lead_time, {
      fonte: 'sem_dados',
      lead_time: null,
      desvio_lead_time: null,
      lead_times_do_sku_dias: null,
    })
    d.calculo.estoque_seguranca.estoque_seguranca = null
    Object.assign(d.calculo.ponto_pedido, { ponto_pedido: null, sem_ponto_porque: 'sem_dados' })
  })
  await abrirConta(page)
  await expect(conta(page)).toContainText('não houve nenhum dia normal')
  await expect(conta(page)).toContainText('não há pedidos recebidos')
  await expect(conta(page)).toContainText('Falta de dados para o ponto de pedido.')
  await expect(conta(page)).toContainText('Venda média por dia: não foi possível calcular.')
  await expect(conta(page)).toContainText('Reserva, em unidades: não foi possível calcular.')
})

test.describe('gráfico', () => {
  const comVaos = [
    dia(0, { estoque: null }),
    dia(1, { estoque: 5 }),
    dia(2, { estoque: null }),
    dia(3, { estoque: 0, ruptura: true }),
    dia(4, { campanha: true }),
  ]

  test('null vira vão, nunca zero; faltas e campanhas marcadas', () => {
    const s = serieDoGrafico(comVaos)
    expect(s.estoque).toEqual([null, 5, null, 0, 100])
    expect(s.isolados).toEqual([false, true, false, false, false])
    expect(s.ruptura).toEqual([null, null, null, 1, null])
    expect(s.campanha).toEqual([null, null, null, null, 1])
  })

  test('resumo em texto', () => {
    expect(resumoDaSerie(comVaos)).toBe(
      'Faltou estoque em 1 dos 5 dias. Houve campanha em 1 dia. Sem leitura de estoque em 2 dias.',
    )
    expect(resumoDaSerie([dia(0)])).toBe('Não faltou estoque no único dia mostrado.')
    expect(resumoDaSerie([])).toBe('Não há dias para mostrar.')
  })

  test('desenha com legenda, ajusta a largura e só carrega na ficha', async ({ page }) => {
    const pedidos: string[] = []
    page.on('request', (p) => {
      if (/echarts|zrender/i.test(p.url())) pedidos.push(p.url())
    })
    await simularCompras(page)
    await page.goto('/compras')
    await expect(page.getByRole('tablist')).toBeVisible()
    expect(pedidos).toEqual([])

    await abrir(page, (d) => (d.serie_diaria = comVaos))
    const desenho = grafico(page).locator('canvas')
    await expect(desenho).toBeVisible()
    expect(pedidos.length).toBeGreaterThan(0)
    await expect(grafico(page).getByRole('list', { name: 'Legenda do gráfico' })).toContainText(
      'Faixa rosa embaixo: faltou estoque',
    )
    const antes = (await desenho.boundingBox())!.width
    await page.setViewportSize({ width: 900, height: 700 })
    await expect.poll(async () => (await desenho.boundingBox())!.width).toBeLessThan(antes)
  })

  test('troca o período sem apagar o resto, e guarda no endereço', async ({ page }) => {
    const periodos: string[] = []
    page.on('request', (p) => {
      const url = new URL(p.url())
      if (url.pathname.startsWith('/api/skus/')) periodos.push(url.searchParams.get('periodo')!)
    })
    await abrir(page)
    await expect(grafico(page)).toContainText('Faltou estoque em 6 dos 90 dias.')
    await botao(page, 'Todo o histórico').click()
    await expect(page).toHaveURL('/skus/SKU-001?periodo=historico')
    await expect(botao(page, 'Todo o histórico')).toHaveAttribute('aria-pressed', 'true')
    await expect(page.getByText('Calculando...')).toBeHidden()
    await page.reload()
    await expect(botao(page, 'Todo o histórico')).toHaveAttribute('aria-pressed', 'true')
    expect(periodos).toEqual(['90d', 'historico', 'historico'])
  })

  test('erro ao trocar o período: a ficha continua, e dá para tentar de novo', async ({
    page,
  }) => {
    let ligada = false
    await page.route(rotaDaFicha('SKU-001'), (rota) => {
      const historico = rota.request().url().includes('historico')
      if (historico && !ligada) {
        return rota.fulfill({ status: 500, json: erroApi('erro_interno') })
      }
      return rota.fulfill({
        json: ficha((d) => (d.periodo_serie = historico ? 'historico' : '90d')),
      })
    })
    await page.goto('/skus/SKU-001')
    await botao(page, 'Todo o histórico').click()
    await expect(grafico(page).getByRole('alert')).toContainText('Mensagem da API (erro_interno).')
    await expect(situacao(page)).toBeVisible()
    await expect(grafico(page).locator('canvas')).toBeVisible()
    ligada = true
    await botao(page, 'Tentar de novo').click()
    await expect(grafico(page).getByRole('alert')).toBeHidden()
  })

  test('troca rápida de período: a resposta atrasada não vale', async ({ page }) => {
    let liberar = () => {}
    const espera = new Promise<void>((ok) => (liberar = ok))
    await page.route(rotaDaFicha('SKU-001'), async (rota) => {
      if (!rota.request().url().includes('historico')) return rota.fulfill({ json: ficha() })
      await espera
      await rota
        .fulfill({
          json: ficha((d) => {
            d.periodo_serie = 'historico'
            d.serie_diaria = [dia(0)]
          }),
        })
        .catch(() => {})
    })
    await page.goto('/skus/SKU-001')
    await botao(page, 'Todo o histórico').click()
    await expect(page.getByText('Calculando...')).toBeVisible()
    await expect(situacao(page)).toBeVisible()
    await botao(page, 'Últimos 90 dias').click()
    await expect(page.getByText('Calculando...')).toBeHidden()
    liberar()
    await page.waitForTimeout(300)
    await expect(grafico(page)).toContainText('Faltou estoque em 6 dos 90 dias.')
  })

  test('série vazia', async ({ page }) => {
    await abrir(page, (d) => (d.serie_diaria = []))
    await expect(grafico(page)).toContainText('Não há dias para mostrar.')
    await expect(grafico(page).locator('canvas')).toHaveCount(0)
  })

  test('se o gráfico não carrega, o resto funciona', async ({ page }) => {
    await page.route(
      (url) => url.pathname.includes('/src/graficos/echarts'),
      (rota) => rota.abort(),
    )
    await abrir(page)
    await expect(grafico(page)).toContainText('Não foi possível mostrar o gráfico.')
    await expect(grafico(page)).toContainText('Faltou estoque em 6 dos 90 dias.')
    await abrirConta(page)
    await expect(conta(page)).toContainText('Venda média por dia: 6,65.')
    await botao(page, 'Todo o histórico').click()
    await expect(botao(page, 'Todo o histórico')).toHaveAttribute('aria-pressed', 'true')
  })
})

test('SKU com caracteres especiais: link, endereço direto e API codificados', async ({ page }) => {
  const sku = 'AB #1?%&+ç.2'
  await simularCompras(page, compras([sugestao({ sku, descricao: 'Especial' })]))
  await simularFicha(
    page,
    ficha((d) => Object.assign(d.cadastro, { sku, descricao: 'Especial' })),
  )
  await page.goto('/compras')
  await page.getByRole('link', { name: 'Especial' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Especial')
  await page.reload()
  await expect(page.getByRole('main')).toContainText(sku)
})

test('não avaliado também é link', async ({ page }) => {
  await simularCompras(
    page,
    compras([], (c) => {
      c.nao_avaliados = [{ sku: 'SKU-001', descricao: 'Sem prazo', motivos: ['sem_lead_time'] }]
    }),
  )
  await simularFicha(page)
  await page.goto('/compras')
  await page.getByText('1 produto não pôde ser avaliado').click()
  await page.getByRole('link', { name: 'Sem prazo' }).click()
  await expect(page).toHaveURL('/skus/SKU-001')
})

test('voltar mantém a aba e as linhas, pelo link, pelo navegador e após recarregar', async ({
  page,
}) => {
  const muitas = Array.from({ length: 120 }, (_, i) =>
    sugestao({ sku: 'SKU-001', grupo: 'proximas', valor: i }),
  )
  await simularCompras(page, compras(muitas))
  await simularFicha(page)
  await page.goto('/compras')
  await page.getByRole('tab', { name: /^Próximas/ }).click()
  await page.getByRole('button', { name: 'Mostrar mais' }).click()
  const linhas = page.getByRole('tabpanel').locator('tbody tr')
  const conferir = async () => {
    await expect(page.getByRole('tab', { name: /^Próximas/ })).toHaveAttribute(
      'aria-selected',
      'true',
    )
    await expect(linhas).toHaveCount(100)
  }
  await conferir()
  await linhas.nth(70).getByRole('link').click()
  await page.reload()
  await botao(page, 'Todo o histórico').click()
  await page.getByRole('link', { name: 'Voltar para Compras' }).click()
  await expect(page).toHaveURL('/compras?aba=proximas&proximas=100')
  await conferir()
  await linhas.nth(0).getByRole('link').click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Produto fictício')
  await page.goBack()
  await conferir()
})

test('menu "Compras" já em Compras: tela e endereço voltam juntos ao começo', async ({ page }) => {
  await simularCompras(page, compras([sugestao({ grupo: 'proximas' })]))
  await page.goto('/compras?aba=proximas')
  const aba = (nome: RegExp) => page.getByRole('tab', { name: nome })
  await expect(aba(/^Próximas/)).toHaveAttribute('aria-selected', 'true')
  await page.getByRole('link', { name: 'Compras', exact: true }).click()
  await expect(page).toHaveURL('/compras')
  await expect(aba(/^Pedir agora/)).toHaveAttribute('aria-selected', 'true')
})

test('404: não encontramos, com botão para Compras', async ({ page }) => {
  await simularCompras(page)
  await page.route(rotaDaFicha('NADA'), (rota) =>
    rota.fulfill({ status: 404, json: erroApi('sku_nao_encontrado') }),
  )
  await page.goto('/skus/NADA')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Não encontramos este produto')
  await page.getByRole('link', { name: 'Ir para Compras' }).click()
  await expect(page).toHaveURL('/compras')
})

test('código com barra: explica que o servidor não aceita', async ({ page }) => {
  await page.route(rotaDaFicha('A/B'), (rota) =>
    rota.fulfill({ status: 404, json: erroApi('nao_encontrado') }),
  )
  await page.goto('/skus/A%2FB')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(
    'Não é possível abrir este produto',
  )
})

/** Muda de endereço sem recarregar, como o voltar/avançar do navegador. */
const irSemRecarregar = (page: Page, caminho: string) =>
  page.evaluate((c) => {
    history.pushState(history.state, '', c)
    dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
  }, caminho)

test('troca rápida de SKU: a resposta atrasada do anterior não aparece', async ({ page }) => {
  let liberar = () => {}
  const espera = new Promise<void>((ok) => (liberar = ok))
  await page.route(rotaDaFicha('LENTO'), async (rota) => {
    await espera
    await rota
      .fulfill({ json: ficha((d) => (d.cadastro.descricao = 'Produto lento')) })
      .catch(() => {})
  })
  await simularFicha(page)
  await page.goto('/skus/LENTO')
  await expect(page.getByText('Calculando...')).toBeVisible()
  await irSemRecarregar(page, '/skus/SKU-001')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Produto fictício')
  liberar()
  await page.waitForTimeout(300)
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Produto fictício')

  // De uma ficha pronta para outra: nada da anterior fica.
  await simularFicha(
    page,
    ficha((d) => Object.assign(d.cadastro, { sku: 'OUTRO', descricao: 'Outro produto' })),
  )
  await irSemRecarregar(page, '/skus/OUTRO')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Outro produto')
  await expect(page.getByRole('main')).not.toContainText('SKU-001')
})

for (const [codigo, destino, resposta] of [
  ['dados_nao_carregados', '/arquivos', vazia],
  ['parametros_ausentes', '/parametros', comDados],
] as const) {
  test(`409 ${codigo}: leva para ${destino}`, async ({ page }) => {
    await simularParametros(page)
    await page.route(rotaDaFicha('SKU-001'), async (rota) => {
      await simularSituacao(page, resposta)
      await rota.fulfill({ status: 409, json: erroApi(codigo) })
    })
    await page.goto('/skus/SKU-001')
    await expect(page).toHaveURL(destino)
  })
}

test('409 parametros_fora_dos_limites: fica e oferece corrigir', async ({ page }) => {
  await simularParametros(page, gravados())
  await page.route(rotaDaFicha('SKU-001'), (rota) =>
    rota.fulfill({ status: 409, json: erroApi('parametros_fora_dos_limites') }),
  )
  await page.goto('/skus/SKU-001')
  await expect(page.getByRole('link', { name: 'Corrigir parâmetros' })).toBeVisible()
  await expect(page).toHaveURL('/skus/SKU-001')
})

for (const { nome, status, mensagem } of [
  { nome: '500', status: 500, mensagem: 'Mensagem da API (erro_interno).' },
  { nome: 'API desligada', status: 0, mensagem: 'Não foi possível falar com o servidor.' },
]) {
  test(`${nome}: mensagem e "Tentar de novo"`, async ({ page }) => {
    let ligada = false
    await page.route(rotaDaFicha('SKU-001'), (rota) => {
      if (ligada) return rota.fulfill({ json: ficha() })
      return status ? rota.fulfill({ status, json: erroApi('erro_interno') }) : rota.abort()
    })
    await page.goto('/skus/SKU-001')
    await expect(page.getByRole('alert')).toContainText(mensagem)
    ligada = true
    await botao(page, 'Tentar de novo').click()
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Produto fictício')
    await expect(page.getByRole('heading', { level: 1 })).toBeFocused()
  })
}

test('só com o teclado: voltar, período e conta', async ({ page }) => {
  await abrir(page)
  await irAte(page, page.getByRole('link', { name: 'Voltar para Compras' }))
  await irAte(page, botao(page, 'Todo o histórico'))
  await page.keyboard.press('Enter')
  await expect(botao(page, 'Todo o histórico')).toHaveAttribute('aria-pressed', 'true')
  await expect(botao(page, 'Todo o histórico')).toBeFocused()
  await irAte(page, page.locator('summary').first())
  await page.keyboard.press('Enter')
  await expect(conta(page).getByRole('heading', { name: 'Classe ABC' })).toBeVisible()
})

test.describe('tela de 360px', () => {
  test.use({ viewport: { width: 360, height: 720 } })

  test('não rola para o lado, com textos longos e a conta aberta', async ({ page }) => {
    const sku = 'S'.repeat(64)
    await simularFicha(
      page,
      ficha((d) => {
        Object.assign(d.cadastro, {
          sku,
          descricao: 'D'.repeat(120),
          marca: 'M'.repeat(200),
          categoria: 'C'.repeat(200),
        })
        Object.assign(d.situacao_estoque, {
          estoque_atual: 2147483647,
          capital: 9_999_999_999.99,
          situacao: 'parado',
          motivo_parado: 'sem_venda_90_dias',
          observacao_decisao: 'o'.repeat(500),
          decisao: 'decidido',
        })
        d.calculo.lead_time.lead_times_do_sku_dias = Array(200).fill(365)
      }),
    )
    await page.goto(`/skus/${sku}`)
    await expect(grafico(page).locator('canvas')).toBeVisible()
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
    // O cadastro fica em duas colunas.
    const cadastro = page.locator('.cadastro > div')
    const [a, b] = [await cadastro.nth(0).boundingBox(), await cadastro.nth(1).boundingBox()]
    expect(a!.y).toBe(b!.y)
    await abrirConta(page)
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
  })
})

test('sugestão que já está em um pedido aprovado', async ({ page }) => {
  const conta = {
    posicao: 40,
    ponto_pedido_do_dia: 91,
    lead_time_dias: 10,
    revisao_dias: 14,
    demanda_lead_time: 66.5,
    demanda_lead_time_mais_revisao: 159.6,
    estoque_seguranca: 24,
    quantidade_antes_do_arredondamento: 143.6,
    lote: 12,
    pedido_minimo: 12,
    unidade_compra: 'un',
    quantidade_depois_do_arredondamento: 144,
  }
  await abrir(page, (d) => {
    d.sugestoes_compra = [
      { ...sugestao({ ja_aprovada: true }), conta },
      { ...sugestao({ data_limite: '2026-07-20', grupo: 'proximas' }), conta },
    ]
  })
  await expect(linhas(page)).toHaveCount(2)
  await expect(linhas(page).nth(0)).toContainText('Já aprovada')
  await expect(linhas(page).nth(1)).not.toContainText('Já aprovada')
})
