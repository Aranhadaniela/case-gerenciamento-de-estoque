import { readFileSync } from 'node:fs'
import {
  compras,
  ROTA_COMPRAS,
  ROTA_PLANILHA,
  simularCompras,
  sugestao,
} from '../apoio/compras'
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
import { irAte, sobraLateral } from '../apoio/tela'
import type { Page } from '@playwright/test'

test.beforeEach(async ({ page }) => {
  await simularSituacao(page, { ...comDados, tem_parametros: true })
})

const aba = (page: Page, nome: string) => page.getByRole('tab', { name: new RegExp(`^${nome} \\(`) })
const painel = (page: Page) => page.getByRole('tabpanel')
/** Na aba "Fora do orçamento": um bloco por produto, com as compras dele. */
const produtos = (page: Page) => painel(page).locator('.produto')
const comprasDe = (page: Page, i: number) => produtos(page).nth(i).getByRole('listitem')
const nomes = (page: Page) => painel(page).getByRole('heading', { level: 2 })
/** Linhas da aba aberta, sem o cabeçalho. */
const linhas = (page: Page) => painel(page).locator('tbody tr')
const botaoPlanilha = (page: Page) => page.getByRole('button', { name: 'Baixar planilha' })

const tresGrupos = [
  sugestao({ sku: 'B', descricao: 'Segundo agora' }),
  sugestao({ sku: 'A', descricao: 'Primeiro agora' }),
  sugestao({ sku: 'D', descricao: 'Próximo tarde', grupo: 'proximas', data_limite: '2026-08-02' }),
  sugestao({ sku: 'E', descricao: 'Próximo cedo', grupo: 'proximas', data_limite: '2026-07-20' }),
  ...([
    ['H', 'Margem menor', 10],
    ['G', 'Empate G', 900],
    ['F', 'Empate F', 900],
  ] as const).map(([sku, descricao, margem_protegida]) =>
    sugestao({
      sku,
      descricao,
      margem_protegida,
      grupo: 'fora_do_orcamento',
      motivo_orcamento: 'nao_cabe_no_saldo',
    }),
  ),
]

test('topo, três abas com quantidade e valor da API, ordem de cada uma e uma só consulta', async ({
  page,
}) => {
  let consultas = 0
  await page.route(ROTA_COMPRAS, (rota) => {
    consultas++
    expect(new URL(rota.request().url()).search).toBe('')
    return rota.fulfill({ json: compras(tresGrupos) })
  })
  await page.goto('/compras')
  await expect(page.getByRole('main')).toContainText(
    'As compras sugeridas usam R$ 80.000,00 do orçamento de R$ 100.000,00. Sobram R$ 20.000,00.',
  )
  await expect(page.getByText('A planilha traz o plano completo.')).toBeVisible()
  await expect(page.getByRole('tab')).toHaveText([
    'Pedir agora (2)',
    'Próximas (2)',
    'Fora do orçamento (3)',
  ])

  await expect(aba(page, 'Pedir agora')).toHaveAttribute('aria-selected', 'true')
  await expect(painel(page)).toContainText('Valor total: R$ 11.111,11.')
  await expect(linhas(page)).toContainText(['Primeiro agora', 'Segundo agora'])

  await aba(page, 'Próximas').click()
  await expect(painel(page)).toContainText('Valor total: R$ 22.222,22.')
  await expect(linhas(page)).toContainText(['Próximo cedo', 'Próximo tarde'])

  await aba(page, 'Fora do orçamento').click()
  await expect(painel(page)).toContainText('Valor total: R$ 33.333,33.')
  await expect(nomes(page)).toHaveText(['Empate F', 'Empate G', 'Margem menor'])
  expect(consultas).toBe(1)
})

const fora = (sku: string, data_limite: string, mudancas: Parameters<typeof sugestao>[0] = {}) =>
  sugestao({
    sku,
    descricao: `Produto ${sku}`,
    data_limite,
    grupo: 'fora_do_orcamento',
    motivo_orcamento: 'nao_cabe_no_saldo',
    ...mudancas,
  })

async function abrirFora(page: Page, sugestoes: ReturnType<typeof sugestao>[]) {
  await simularCompras(page, compras(sugestoes))
  await page.goto('/compras')
  await aba(page, 'Fora do orçamento').click()
}

test('fora do orçamento: um bloco por produto, pela maior margem, compras por data', async ({
  page,
}) => {
  await abrirFora(page, [
    fora('B', '2026-09-01', { margem_protegida: 10, valor: 100 }),
    fora('A', '2026-08-01', { margem_protegida: 500 }),
    fora('C', '2026-07-15', { margem_protegida: 800 }),
    // A maior margem de B puxa o produto inteiro.
    fora('B', '2026-07-01', { margem_protegida: 900, valor: 200 }),
    fora('A', '2026-07-01', { margem_protegida: 100 }),
    fora('D', '2026-07-01', { margem_protegida: 800 }), // empate com C: decide o SKU
  ])
  await expect(nomes(page)).toHaveText(['Produto B', 'Produto C', 'Produto D', 'Produto A'])
  await expect(comprasDe(page, 0)).toContainText([/01\/07\/2026/, /01\/09\/2026/])
  await expect(comprasDe(page, 3)).toContainText([/01\/07\/2026/, /01\/08\/2026/])
  // Código e fornecedor uma vez; nenhum valor somado.
  await expect(produtos(page).nth(0).getByText('B · Fornecedor F01')).toHaveCount(1)
  await expect(produtos(page).nth(0).getByRole('link')).toHaveCount(1)
  await expect(produtos(page).nth(0)).not.toContainText(/R\$\s300,00/)
  await expect(painel(page).getByRole('list', { name: 'Compras de Produto B' })).toBeVisible()
})

test('fora do orçamento: motivo curto em cada compra e a explicação uma vez', async ({ page }) => {
  const motivos = [
    ['nao_cabe_no_saldo', 'Não cabe no orçamento'],
    ['depende_da_compra_anterior', 'Depende da compra anterior'],
    ['depende_da_compra_anterior', 'Depende da compra anterior'],
    ['margem_negativa_ou_zero', 'Margem negativa ou zero'],
    ['motivo_novo', 'Motivo que esta tela ainda não conhece.'],
  ] as const
  await abrirFora(
    page,
    motivos.map(([codigo], i) =>
      fora('A', `2026-07-0${i + 1}`, {
        motivo_orcamento: codigo as never,
        alertas: codigo === 'margem_negativa_ou_zero' ? [codigo, 'pouco_historico'] : [],
      }),
    ),
  )
  for (const [i, [, texto]] of motivos.entries()) {
    await expect(comprasDe(page, 0).nth(i).locator('.motivo')).toHaveText(texto)
  }
  await expect(painel(page).getByText(/"Depende da compra anterior":/)).toHaveCount(1)
  // O alerta igual ao motivo não repete; os outros continuam.
  await expect(comprasDe(page, 0).nth(3).getByText('Margem negativa ou zero')).toHaveCount(1)
  await expect(comprasDe(page, 0).nth(3)).toContainText('Pouco histórico de vendas.')
})

test('sem compra dependente, a explicação não aparece', async ({ page }) => {
  await abrirFora(page, [fora('A', '2026-07-01')])
  await expect(painel(page)).not.toContainText('Depende da compra anterior')
})

test('fora do orçamento: "Mostrar mais" traz 20 produtos, sem dividir nenhum', async ({ page }) => {
  // 45 produtos com 3 compras cada.
  const muitas = Array.from({ length: 135 }, (_, i) =>
    fora(`S${String(Math.floor(i / 3)).padStart(2, '0')}`, `2026-07-0${(i % 3) + 1}`),
  )
  await abrirFora(page, muitas)
  const mais = page.getByRole('button', { name: 'Mostrar mais' })
  const itens = painel(page).getByRole('listitem')
  await expect(produtos(page)).toHaveCount(20)
  await expect(itens).toHaveCount(60)
  await mais.click()
  await expect(produtos(page)).toHaveCount(40)
  await expect(nomes(page).nth(20)).toBeFocused()
  await expect(page).toHaveURL('/compras?aba=fora_do_orcamento&fora_do_orcamento=40')
  await mais.click()
  await expect(produtos(page)).toHaveCount(45)
  await expect(itens).toHaveCount(135)
  await expect(mais).toBeHidden()
  await page.reload()
  await expect(produtos(page)).toHaveCount(45)
})

for (const [grupo, nome, frase] of [
  ['agora', 'Pedir agora', 'Cabe no orçamento e precisa ser pedida já.'],
  ['proximas', 'Próximas', 'Cabe no orçamento e pode ser pedida mais para a frente.'],
  ['fora_do_orcamento', 'Fora do orçamento', 'Não entrou no orçamento. O motivo aparece nela.'],
] as const) {
  test(`uma sugestão só em "${nome}": singular`, async ({ page }) => {
    await simularCompras(page, compras([sugestao({ grupo })]))
    await page.goto('/compras')
    await aba(page, nome).click()
    await expect(painel(page)).toContainText(frase)
  })
}

test('a linha mostra produto com link, datas, quantidade em unidade ou caixa e valor', async ({
  page,
}) => {
  await simularCompras(
    page,
    compras([
      sugestao({ sku: 'A', quantidade_unidades: 24, caixas: 2, unidades_por_caixa: 12 }),
      sugestao({ sku: 'B', quantidade_unidades: 12, caixas: 1, unidades_por_caixa: 12 }),
      sugestao({ sku: 'C', quantidade_unidades: 7 }),
    ]),
  )
  await page.goto('/compras')
  await expect(page.getByRole('columnheader')).toHaveText([
    'Produto',
    'Pedir até',
    'Chegada prevista',
    'Quantidade',
    'Valor',
  ])
  await expect(linhas(page).nth(0).getByRole('cell')).toHaveText([
    /Produto fictício\s*A · Fornecedor F01/,
    '01/07/2026',
    '11/07/2026',
    '24 un (2 caixas)',
    'R$ 1.500,00',
  ])
  await expect(linhas(page).nth(1)).toContainText('12 un (1 caixa)')
  await expect(linhas(page).nth(2)).toContainText('7 un')
  await expect(linhas(page).nth(2)).not.toContainText('caixa')
  await expect(linhas(page).nth(0).getByRole('link')).toHaveAttribute('href', '/skus/A')
})

test('cada alerta em texto, e um código desconhecido não quebra', async ({ page }) => {
  await simularCompras(
    page,
    compras([
      sugestao({
        sku: 'A',
        alertas: [
          'chegada_apos_fim_do_estoque',
          'lote_minimo_acima_da_cobertura',
          'margem_negativa_ou_zero',
          'pouco_historico',
        ],
        data_estoque_acaba: '2026-07-05',
      }),
      sugestao({ sku: 'B', alertas: ['chegada_apos_fim_do_estoque'] }),
      sugestao({ sku: 'C', alertas: ['codigo_novo' as never] }),
      // Com data mas sem o alerta, não se fala em falta.
      sugestao({ sku: 'D', data_estoque_acaba: '2026-09-09' }),
    ]),
  )
  await page.goto('/compras')
  for (const texto of [
    'Chega depois que o estoque acaba, em 05/07/2026.',
    'O mínimo de compra é muito para o quanto o produto vende.',
    'Margem negativa ou zero.',
    'Pouco histórico de vendas.',
  ]) {
    await expect(linhas(page).nth(0)).toContainText(texto)
  }
  await expect(linhas(page).nth(1).locator('.alerta')).toHaveText(
    'Chega depois que o estoque acaba.',
  )
  await expect(linhas(page).nth(2)).toContainText('aviso que esta tela ainda não conhece')
  await expect(linhas(page).nth(3)).not.toContainText('09/09/2026')
})

test('o mesmo SKU duas vezes vira duas linhas', async ({ page }) => {
  const erros: string[] = []
  page.on('pageerror', (e) => erros.push(e.message))
  await simularCompras(
    page,
    compras([sugestao({ valor: 100 }), sugestao({ valor: 200 })]), // mesmo SKU e mesma data
  )
  await page.goto('/compras')
  await expect(linhas(page)).toContainText(['R$ 100,00', 'R$ 200,00'])
  await expect(aba(page, 'Pedir agora')).toHaveText('Pedir agora (2)')
  expect(erros).toEqual([])
})

test('nenhuma compra: cada aba tem uma frase, sem tabela', async ({ page }) => {
  await simularCompras(page)
  await page.goto('/compras')
  for (const [nome, frase] of [
    ['Pedir agora', 'Nenhuma compra para pedir agora.'],
    ['Próximas', 'Nenhuma compra para os próximos dias.'],
    ['Fora do orçamento', 'Nenhuma compra ficou fora do orçamento.'],
  ] as const) {
    await aba(page, nome).click()
    await expect(painel(page)).toContainText(frase)
    await expect(page.getByRole('table')).toHaveCount(0)
  }
  await expect(page.locator('details')).toHaveCount(0)
})

test('uma aba vazia entre outras com compras', async ({ page }) => {
  await simularCompras(page, compras([sugestao()]))
  await page.goto('/compras')
  await aba(page, 'Próximas').click()
  await expect(painel(page)).toContainText('Nenhuma compra para os próximos dias.')
  await expect(page.getByRole('table')).toHaveCount(0)
})

test('mais de 50 linhas: "Mostrar mais" leva o foco à primeira nova', async ({ page }) => {
  const muitas = Array.from({ length: 120 }, (_, i) =>
    sugestao({ sku: `S${String(i).padStart(3, '0')}` }),
  )
  await simularCompras(page, compras(muitas))
  await page.goto('/compras')
  const mais = page.getByRole('button', { name: 'Mostrar mais' })
  await expect(linhas(page)).toHaveCount(50)
  await mais.click()
  await expect(linhas(page)).toHaveCount(100)
  await expect(linhas(page).nth(50)).toBeFocused()
  await mais.focus()
  await page.keyboard.press('Enter')
  await expect(linhas(page)).toHaveCount(120)
  await expect(linhas(page).nth(100)).toBeFocused()
  await expect(linhas(page).nth(100)).toHaveCSS('outline-style', 'solid')
  await expect(mais).toBeHidden()

  // Trocar de aba não esquece quantas estavam à mostra.
  await aba(page, 'Próximas').click()
  await aba(page, 'Pedir agora').click()
  await expect(linhas(page)).toHaveCount(120)
})

for (const [quantos, titulo] of [
  [1, '1 produto não pôde ser avaliado'],
  [3, '3 produtos não puderam ser avaliados'],
] as const) {
  test(`não avaliados (${quantos}): recolhidos, com o motivo em texto`, async ({ page }) => {
    const itens = [
      { sku: 'N1', descricao: 'Sem venda', motivos: ['sem_demanda_conhecida', 'sem_lead_time'] },
      { sku: 'N2', descricao: 'Sem leitura', motivos: ['sem_leitura_de_estoque'] },
      { sku: 'N3', descricao: 'Novo', motivos: ['motivo_novo'] },
    ].slice(0, quantos)
    await simularCompras(
      page,
      compras([], (c) => (c.nao_avaliados = itens as never)),
    )
    await page.goto('/compras')
    const lista = page.locator('details li')
    await expect(page.getByText(titulo)).toBeVisible()
    await expect(lista.first()).toBeHidden()
    await page.getByText(titulo).click()
    await expect(lista).toHaveCount(quantos)
    await expect(lista.first()).toHaveText(
      'Sem venda (N1): Não há dias suficientes para saber quanto vende; não se sabe o prazo de entrega.',
    )
    if (quantos === 3) {
      await expect(lista.nth(1)).toContainText('Não há leitura de estoque na data mais recente.')
      await expect(lista.nth(2)).toContainText('Motivo desconhecido.')
    }
  })
}

test('null nunca vira zero', async ({ page }) => {
  await simularCompras(
    page,
    compras(
      [sugestao({ valor: null as never, quantidade_unidades: null as never })],
      (c) => {
        Object.assign(c.totais, { valor_usado: null, orcamento: null, saldo: null })
        Object.assign(c.totais.grupos.agora, { valor: null })
      },
    ),
  )
  await page.goto('/compras')
  const nao = 'não foi possível calcular'
  await expect(page.getByRole('main')).toContainText(
    `As compras sugeridas usam ${nao} do orçamento de ${nao}. Sobram ${nao}.`,
  )
  await expect(painel(page)).toContainText(`Valor total: ${nao}.`)
  await expect(linhas(page).getByRole('cell').nth(3)).toHaveText(nao)
  await expect(linhas(page).getByRole('cell').nth(4)).toHaveText(nao)
  await expect(page.getByRole('main')).not.toContainText(/R\$\s0,00|NaN|null/)
})

test.describe('planilha', () => {
  const xlsx = (cabecalhos: Record<string, string> = {}) => ({
    body: Buffer.from('PK conteúdo fictício'),
    headers: {
      'content-type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      ...cabecalhos,
    },
  })

  for (const [caso, cabecalhos, nome] of [
    [
      'com o nome da API',
      { 'content-disposition': 'attachment; filename="plano_de_compras_2026-06-30.xlsx"' },
      'plano_de_compras_2026-06-30.xlsx',
    ],
    ['sem cabeçalho, com o nome padrão', {}, 'plano_de_compras.xlsx'],
  ] as const) {
    test(`baixa ${caso} e libera o endereço`, async ({ page }) => {
      await page.addInitScript(() => {
        const liberados: string[] = []
        const original = URL.revokeObjectURL.bind(URL)
        URL.revokeObjectURL = (u) => (liberados.push(u), original(u))
        Object.assign(window, { liberados })
      })
      await simularCompras(page)
      await page.route(ROTA_PLANILHA, (rota) => rota.fulfill(xlsx(cabecalhos)))
      await page.goto('/compras')
      const download = page.waitForEvent('download')
      await botaoPlanilha(page).click()
      const arquivo = await download
      expect(arquivo.suggestedFilename()).toBe(nome)
      expect(readFileSync(await arquivo.path(), 'utf8')).toContain('PK')
      await expect
        .poll(() => page.evaluate(() => (window as unknown as { liberados: string[] }).liberados))
        .toEqual([arquivo.url()])
    })
  }

  test('enquanto prepara, o botão desliga; dois cliques são uma chamada', async ({ page }) => {
    await simularCompras(page)
    let chamadas = 0
    let liberar = () => {}
    const espera = new Promise<void>((ok) => (liberar = ok))
    await page.route(ROTA_PLANILHA, async (rota) => {
      chamadas++
      await espera
      await rota.fulfill(xlsx())
    })
    await page.goto('/compras')
    await botaoPlanilha(page).dblclick()
    await expect(page.getByRole('button', { name: 'Preparando planilha...' })).toBeDisabled()
    const download = page.waitForEvent('download')
    liberar()
    await download
    await expect(botaoPlanilha(page)).toBeFocused()
    expect(chamadas).toBe(1)
  })

  for (const { nome, falhar, mensagem } of [
    {
      nome: 'erro da API',
      falhar: { status: 409, json: erroApi('parametros_fora_dos_limites') },
      mensagem: 'Mensagem da API (parametros_fora_dos_limites).',
    },
    {
      nome: '500 sem JSON',
      falhar: { status: 502, body: 'Bad Gateway' },
      mensagem: 'Não foi possível falar com o servidor.',
    },
    { nome: 'API desligada', falhar: null, mensagem: 'Não foi possível falar com o servidor.' },
  ]) {
    test(`${nome}: erro perto do botão, lista na tela`, async ({ page }) => {
      await simularCompras(page, compras([sugestao()]))
      let ligada = false
      await page.route(ROTA_PLANILHA, (rota) => {
        if (ligada) return rota.fulfill(xlsx())
        return falhar ? rota.fulfill(falhar) : rota.abort()
      })
      await page.goto('/compras')
      await botaoPlanilha(page).click()
      await expect(page.getByRole('alert')).toContainText(mensagem)
      await expect(linhas(page)).toHaveCount(1)
      await expect(page).toHaveURL('/compras')

      ligada = true
      const download = page.waitForEvent('download')
      await botaoPlanilha(page).click()
      await download
      await expect(page.getByRole('alert')).toBeHidden()
    })
  }

  test('sair antes do arquivo chegar não baixa nada', async ({ page }) => {
    await simularParametros(page, gravados())
    await simularCompras(page)
    let liberar = () => {}
    const espera = new Promise<void>((ok) => (liberar = ok))
    await page.route(ROTA_PLANILHA, async (rota) => {
      await espera
      await rota.fulfill(xlsx()).catch(() => {})
    })
    let downloads = 0
    page.on('download', () => downloads++)
    await page.goto('/compras')
    await botaoPlanilha(page).click()
    await page.getByRole('link', { name: 'Parâmetros', exact: true }).click()
    liberar()
    await expect(page.getByRole('heading', { name: 'Parâmetros' })).toBeVisible()
    await page.waitForTimeout(300)
    expect(downloads).toBe(0)
  })
})

for (const [codigo, destino, situacao] of [
  ['dados_nao_carregados', '/arquivos', vazia],
  ['parametros_ausentes', '/parametros', comDados],
] as const) {
  test(`409 ${codigo}: leva para ${destino}`, async ({ page }) => {
    await simularParametros(page)
    await page.route(ROTA_COMPRAS, async (rota) => {
      await simularSituacao(page, situacao)
      await rota.fulfill({ status: 409, json: erroApi(codigo) })
    })
    await page.goto('/compras')
    await expect(page).toHaveURL(destino)
  })
}

test('409 parametros_fora_dos_limites: fica e oferece corrigir', async ({ page }) => {
  await page.route(ROTA_COMPRAS, (rota) =>
    rota.fulfill({ status: 409, json: erroApi('parametros_fora_dos_limites') }),
  )
  await page.goto('/compras')
  await expect(page.getByRole('link', { name: 'Corrigir parâmetros' })).toBeVisible()
  await expect(page).toHaveURL('/compras')
  await expect(botaoPlanilha(page)).toHaveCount(0)
})

for (const { nome, status, mensagem } of [
  { nome: '500', status: 500, mensagem: 'Mensagem da API (erro_interno).' },
  { nome: 'API desligada', status: 0, mensagem: 'Não foi possível falar com o servidor.' },
]) {
  test(`${nome}: mensagem e "Tentar de novo"`, async ({ page }) => {
    let ligada = false
    await page.route(ROTA_COMPRAS, (rota) => {
      if (ligada) return rota.fulfill({ json: compras() })
      return status ? rota.fulfill({ status, json: erroApi('erro_interno') }) : rota.abort()
    })
    await page.goto('/compras')
    await expect(page.getByRole('alert')).toContainText(mensagem)
    ligada = true
    await page.getByRole('button', { name: 'Tentar de novo' }).click()
    await expect(page.getByRole('tablist')).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Compras' })).toBeFocused()
  })
}

test('carregando, e saída antes da resposta sem efeito na outra tela', async ({ page }) => {
  await simularParametros(page, gravados())
  let liberar = () => {}
  const espera = new Promise<void>((ok) => (liberar = ok))
  await page.route(ROTA_COMPRAS, async (rota) => {
    await espera
    await rota
      .fulfill({ status: 409, json: erroApi('dados_nao_carregados') })
      .catch(() => {})
  })
  await page.goto('/compras')
  await expect(page.getByText('Calculando...')).toBeVisible()
  await expect(page.getByRole('main')).not.toContainText(/R\$|\d/)
  const cancelado = page.waitForEvent('requestfailed', (p) =>
    p.url().endsWith('/api/compras-sugeridas'),
  )
  await page.getByRole('link', { name: 'Parâmetros', exact: true }).click()
  await cancelado
  liberar()
  await page.waitForTimeout(300)
  await expect(page).toHaveURL('/parametros')
})

test('abas só com o teclado', async ({ page }) => {
  await simularCompras(page, compras(tresGrupos))
  await page.goto('/compras')
  await irAte(page, aba(page, 'Pedir agora'))
  for (const [tecla, nome] of [
    ['ArrowRight', 'Próximas'],
    ['ArrowRight', 'Fora do orçamento'],
    ['ArrowRight', 'Pedir agora'],
    ['ArrowLeft', 'Fora do orçamento'],
    ['Home', 'Pedir agora'],
    ['End', 'Fora do orçamento'],
  ] as const) {
    await page.keyboard.press(tecla)
    await expect(aba(page, nome)).toBeFocused()
    await expect(aba(page, nome)).toHaveAttribute('aria-selected', 'true')
    await expect(page.getByRole('tabpanel', { name: new RegExp(`^${nome}`) })).toBeVisible()
  }
  await page.keyboard.press('Tab') // só uma aba entra na ordem do Tab
  await expect(painel(page)).toBeFocused()
  await page.keyboard.press('Shift+Tab')
  await expect(aba(page, 'Fora do orçamento')).toBeFocused()
})

test.describe('no fuso America/Sao_Paulo', () => {
  test.use({ timezoneId: 'America/Sao_Paulo' })

  test('as datas não mudam de dia', async ({ page }) => {
    await simularCompras(
      page,
      compras([
        sugestao({
          data_limite: '2026-01-01',
          chegada_prevista: '2026-03-01',
          data_estoque_acaba: '2026-02-01',
          alertas: ['chegada_apos_fim_do_estoque'],
        }),
      ]),
    )
    await page.goto('/compras')
    await expect(linhas(page)).toContainText('01/01/2026')
    await expect(linhas(page)).toContainText('01/03/2026')
    await expect(linhas(page)).toContainText('em 01/02/2026')
  })
})

test.describe('tela de 360px', () => {
  test.use({ viewport: { width: 360, height: 720 } })

  test('cada sugestão vira um bloco com os nomes dos campos, sem rolar para o lado', async ({
    page,
  }) => {
    await simularCompras(
      page,
      compras(
        [
          sugestao({
            sku: 'S'.repeat(64),
            descricao: 'D'.repeat(120),
            grupo: 'fora_do_orcamento',
            motivo_orcamento: 'depende_da_compra_anterior',
            quantidade_unidades: 2147483640,
            caixas: 178956970,
            valor: 9_999_999_999.99,
          }),
        ],
        (c) => {
          Object.assign(c.totais, {
            valor_usado: 9_999_999_999.99,
            orcamento: 9_999_999_999.99,
          })
          c.nao_avaliados = [
            { sku: 'N'.repeat(64), descricao: 'x'.repeat(120), motivos: ['sem_lead_time'] },
          ]
        },
      ),
    )
    await page.goto('/compras')
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
    await aba(page, 'Fora do orçamento').click()
    const campo = comprasDe(page, 0).locator('dl div').first()
    await expect(campo).toContainText('Pedir até')
    await expect(campo).toHaveCSS('display', 'flex') // um campo por linha
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
    await page.locator('summary').click()
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
  })
})

test('"Já aprovada" nas três abas, e a linha continua na lista', async ({ page }) => {
  await simularCompras(
    page,
    compras([
      sugestao({ ja_aprovada: true }),
      sugestao({ sku: 'SKU-002' }),
      sugestao({ grupo: 'proximas', ja_aprovada: true }),
      sugestao({
        grupo: 'fora_do_orcamento',
        motivo_orcamento: 'nao_cabe_no_saldo',
        ja_aprovada: true,
      }),
    ]),
  )
  await page.goto('/compras')
  await expect(painel(page).locator('tbody tr')).toHaveCount(2)
  await expect(painel(page).getByText('Já aprovada', { exact: true })).toHaveCount(1)
  await aba(page, 'Próximas').click()
  await expect(painel(page).getByText('Já aprovada', { exact: true })).toHaveCount(1)
  await aba(page, 'Fora do orçamento').click()
  await expect(painel(page).getByText('Já aprovada', { exact: true })).toBeVisible()
  await expect(page.getByRole('main')).not.toContainText('antes de os dados')
})

for (const [n, texto] of [
  [1, 'Há 1 pedido aprovado antes de os dados ou os parâmetros mudarem.'],
  [3, 'Há 3 pedidos aprovados antes de os dados ou os parâmetros mudarem.'],
] as const) {
  test(`aviso de aprovados antes da mudança: ${n}`, async ({ page }) => {
    await simularCompras(
      page,
      compras([sugestao()], (c) => (c.pedidos_aprovados_antes_da_mudanca = n)),
    )
    await page.goto('/compras')
    await expect(page.locator('p.aviso')).toContainText(texto)
    await expect(
      page.locator('p.aviso').getByRole('link', { name: 'Ver em Preparar pedidos' }),
    ).toHaveAttribute('href', '/preparar-pedidos')
  })
}
