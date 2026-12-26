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
import { simularRupturas } from '../apoio/ruptura'
import { outraVisao, ROTA_VISAO, simularVisao, visaoGeral } from '../apoio/visao'
import type { Page } from '@playwright/test'

const pronta = { ...comDados, tem_parametros: true }

test.beforeEach(async ({ page }) => {
  await simularSituacao(page, pronta)
})

const capital = (page: Page) => page.getByRole('region', { name: 'Capital em produtos parados' })
const partes = (page: Page) =>
  page.getByRole('list', { name: 'Partes do estoque' }).getByRole('listitem')
const linha = (page: Page, titulo: string) =>
  page.getByRole('listitem').filter({ has: page.getByRole('heading', { name: titulo }) })
const PEDIDOS = '1. O que comprar agora'
const PARADOS = '2. O que fazer com o estoque parado'
const NIVEL = '3. Qual nível de serviço adotar'
const faltas = (page: Page) =>
  page.locator('.com-ajuda').filter({ hasText: 'Receita perdida por falta de estoque (ruptura)' })
const titulo = (page: Page) => page.getByRole('heading', { name: 'Visão geral' })

test('destaque, legenda com todas as partes e as três ações', async ({ page }) => {
  await simularVisao(page)
  await page.goto('/')
  await expect(capital(page)).toContainText(
    'R$ 97,7 mil parados, ou 58% dos R$ 167,2 mil em estoque',
  )
  await expect(capital(page)).toContainText(
    'Valores exatos: R$ 97.712,40 parados de R$ 167.200,00 em estoque.',
  )
  await expect(partes(page)).toHaveText([
    /Vendendo normalmente\s*R\$\s69\.487,60\s*42%/,
    /Estoque para muitos dias\s*R\$\s60\.000,00\s*36%/,
    /Sem venda recente\s*R\$\s25\.712,40\s*15%/,
    /Descontinuado\s*R\$\s12\.000,00\s*7%/,
    /Sem dados para avaliar\s*R\$\s0,00\s*0%\s*Não conta como parado\./,
  ])
  await expect(page.locator('.barra .trecho')).toHaveCount(4) // parte zerada não desenha
  await expect(page.locator('.barra')).toHaveCSS('column-gap', '2px')
  await expect(page.getByText(/item(ns)? novo/)).toBeHidden()

  await expect(linha(page, PEDIDOS)).toContainText('R$ 18.250,75')
  await expect(linha(page, PEDIDOS)).toContainText(
    '5 compras. 2 chegam depois que o estoque acaba.',
  )
  await expect(linha(page, PARADOS)).toContainText('R$ 80.000,00')
  await expect(linha(page, PARADOS)).toContainText('8 produtos esperando decisão.')
  await expect(faltas(page)).toContainText('R$ 5.400,50') // receita, não margem
  await expect(linha(page, NIVEL)).toContainText('Mais proteção contra falta exige mais estoque.')
  await expect(page.getByText('2.100')).toBeHidden()
  for (const [nome, destino] of [
    ['Ver compras', '/compras'],
    ['Preparar pedidos com IA', '/preparar-pedidos'],
    ['Comparar níveis', '/simulador'],
    ['Ver produtos', '/estoque-parado'],
    ['Ver faltas', '/ruptura'],
  ] as const) {
    await expect(page.getByRole('main').getByRole('link', { name: nome })).toHaveAttribute(
      'href',
      destino,
    )
  }
})

const VALOR_TOTAL = 'É o valor total desses produtos, a preço de custo.'
const GARANTIA = 'Não é dinheiro garantido: depende do preço de venda.'

test('com excedente: explica o valor logo abaixo dele, sem abrir o "?"', async ({ page }) => {
  await simularVisao(page, outraVisao((v) => (v.estoque_parado.excedente_valor = 41234.5)))
  await page.goto('/')
  await expect(capital(page)).toContainText(VALOR_TOTAL)
  await expect(capital(page)).toContainText(
    /Desse total, R\$\s41\.234,50 são excedente: tudo dos produtos descontinuados ou sem venda recente e, nos demais, só o que passa do limite de dias de estoque\./,
  )
  await expect(capital(page)).toContainText(GARANTIA)
})

test('excedente vazio: sem a frase do excedente', async ({ page }) => {
  await simularVisao(
    page,
    outraVisao((v) => (v.estoque_parado.excedente_valor = null as never)),
  )
  await page.goto('/')
  await expect(capital(page)).toContainText(VALOR_TOTAL)
  await expect(capital(page)).toContainText(GARANTIA)
  await expect(capital(page)).not.toContainText(/Desse total|excedente/)
})

test('destaque abreviado em milhões', async ({ page }) => {
  await simularVisao(
    page,
    outraVisao((v) => {
      v.capital_em_estoque.total = 2_500_000
      v.estoque_parado.capital_parado = 1_234_567.89
    }),
  )
  await page.goto('/')
  await expect(capital(page)).toContainText(
    'R$ 1,2 mi parados, ou 49% dos R$ 2,5 mi em estoque',
  )
  await expect(capital(page)).toContainText('R$ 1.234.567,89 parados de R$ 2.500.000,00')
})

test('parte muito pequena continua visível, e não avaliado aparece separado', async ({ page }) => {
  await simularVisao(
    page,
    outraVisao((v) => {
      v.capital_em_estoque.partes[1]!.capital = 1
      v.capital_em_estoque.partes[4]!.capital = 9000
    }),
  )
  await page.goto('/')
  await expect(partes(page).filter({ hasText: 'Descontinuado' })).toContainText('menos de 1%')
  const pequena = await page.locator('.trecho.descontinuado_com_estoque').boundingBox()
  expect(pequena!.width).toBeGreaterThanOrEqual(3)
  await expect(page.locator('.barra .trecho')).toHaveCount(5)
  await expect(page.locator('.trecho.nao_avaliado')).toHaveCSS('background-color', 'rgb(255, 255, 255)')
  await expect(page.locator('.trecho.nao_avaliado')).toHaveCSS('margin-left', '12px')
})

test('legenda: valores e porcentagens em colunas, à direita, também em 360px', async ({ page }) => {
  await simularVisao(page)
  await page.goto('/')
  for (const largura of [1280, 360]) {
    await page.setViewportSize({ width: largura, height: 800 })
    for (const classe of ['.valor', '.porcento']) {
      const direitas = await partes(page)
        .locator(classe)
        .evaluateAll((es) => es.map((e) => Math.round(e.getBoundingClientRect().right)))
      expect(new Set(direitas).size, `${classe} em ${largura}px`).toBe(1)
    }
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
  }
})

test('"Sem dados para avaliar" some sem itens e sem valor', async ({ page }) => {
  await simularVisao(
    page,
    outraVisao((v) => Object.assign(v.capital_em_estoque.partes[4]!, { skus: 0, capital: 0 })),
  )
  await page.goto('/')
  await expect(partes(page)).toHaveCount(4)
  await expect(capital(page)).not.toContainText('Sem dados para avaliar')
})

test('só "Ver compras" é o botão cheio', async ({ page }) => {
  await simularVisao(page)
  await page.goto('/')
  const link = (nome: string) => page.getByRole('main').getByRole('link', { name: nome })
  await expect(link('Ver compras')).toHaveCSS('background-color', 'rgb(201, 18, 111)')
  for (const nome of ['Preparar pedidos com IA', 'Ver produtos', 'Comparar níveis']) {
    await expect(link(nome)).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)')
  }
})

test('sem compras a fazer, os outros botões continuam com contorno', async ({ page }) => {
  await simularVisao(
    page,
    outraVisao((v) => Object.assign(v.compras.agora, { sugestoes: 0, valor: 0 })),
  )
  await page.goto('/')
  for (const nome of ['Ver produtos', 'Comparar níveis']) {
    await expect(page.getByRole('link', { name: nome })).toHaveClass(/secundario/)
  }
})

for (const [skus, texto] of [
  [1, '1 produto novo, já contado nas partes acima: R$ 300,00.'],
  [3, '3 produtos novos, já contados nas partes acima: R$ 300,00.'],
] as const) {
  test(`itens novos: ${skus}`, async ({ page }) => {
    await simularVisao(
      page,
      outraVisao((v) => (v.capital_em_estoque.itens_novos = { skus, capital: 300 })),
    )
    await page.goto('/')
    await expect(capital(page)).toContainText(texto)
  })
}

test('nada parado, nenhuma compra e nenhuma falta: diz isso e tira os botões', async ({ page }) => {
  await simularVisao(
    page,
    outraVisao((v) => {
      Object.assign(v.estoque_parado, {
        skus_parados: 0,
        capital_parado: 0,
        capital_para_decidir: 0,
        para_decidir: 0,
        decididos: 0,
      })
      Object.assign(v.compras.agora, { sugestoes: 0, valor: 0, chegam_depois_da_falta: 0 })
      v.ruptura.ultimos_90_dias.receita_perdida = 0
    }),
  )
  await page.goto('/')
  await expect(capital(page)).toContainText('Nada parado nos R$ 167,2 mil em estoque.')
  await expect(capital(page)).not.toContainText(VALOR_TOTAL)
  await expect(capital(page)).not.toContainText(GARANTIA)
  await expect(capital(page)).not.toContainText('Desse total')
  await expect(linha(page, PEDIDOS)).toContainText('Nenhuma compra para fazer agora.')
  await expect(linha(page, PARADOS)).toContainText('Nenhum produto parado.')
  await expect(faltas(page)).toContainText('em 90 dias: nenhuma estimada.')
  await expect(page.getByRole('main').getByRole('link')).toHaveText(['Comparar níveis'])
})

test('tudo decidido e falta sem estimativa', async ({ page }) => {
  await simularVisao(
    page,
    outraVisao((v) => {
      v.estoque_parado.para_decidir = 0
      Object.assign(v.ruptura.ultimos_90_dias, { receita_perdida: 0, dias_sem_estimativa: 3 })
    }),
  )
  await page.goto('/')
  await expect(linha(page, PARADOS)).toContainText('Todos os produtos parados já têm decisão.')
  await expect(linha(page, PARADOS).getByRole('link')).toHaveCount(0)
  await expect(faltas(page)).toContainText('não foi possível calcular')
  await expect(faltas(page).getByRole('link', { name: 'Ver faltas' })).toBeVisible()
})

test('estoque zero: não divide por zero', async ({ page }) => {
  await simularVisao(
    page,
    outraVisao((v) => {
      v.capital_em_estoque.total = 0
      v.capital_em_estoque.partes.forEach((p) => (p.capital = 0))
      v.estoque_parado.capital_parado = 0
    }),
  )
  await page.goto('/')
  await expect(capital(page)).toContainText('Não há estoque.')
  await expect(page.locator('.barra')).toHaveCount(0)
  await expect(page.getByRole('main')).not.toContainText(/NaN|Infinity|%/)
})

test('um item só: singular', async ({ page }) => {
  await simularVisao(
    page,
    outraVisao((v) => {
      Object.assign(v.compras.agora, { sugestoes: 1, chegam_depois_da_falta: 1 })
      v.estoque_parado.para_decidir = 1
    }),
  )
  await page.goto('/')
  await expect(linha(page, PEDIDOS)).toContainText('1 compra. Chega depois que o estoque acaba.')
  await expect(linha(page, PARADOS)).toContainText('1 produto esperando decisão.')
})

test('null nunca vira zero', async ({ page }) => {
  const corpo = structuredClone(visaoGeral) as unknown as {
    capital_em_estoque: { total: null; partes: { capital: null }[] }
    estoque_parado: { capital_parado: null; capital_para_decidir: null }
    compras: { agora: { valor: null; chegam_depois_da_falta: null } }
    ruptura: { ultimos_90_dias: { receita_perdida: null } }
  }
  corpo.capital_em_estoque.total = null
  corpo.capital_em_estoque.partes[0]!.capital = null
  corpo.estoque_parado.capital_parado = null
  corpo.estoque_parado.capital_para_decidir = null
  corpo.compras.agora.valor = null
  corpo.compras.agora.chegam_depois_da_falta = null
  corpo.ruptura.ultimos_90_dias.receita_perdida = null
  await simularVisao(page, corpo)
  await page.goto('/')
  await expect(capital(page)).toContainText('Capital parado: não foi possível calcular')
  await expect(capital(page)).toContainText('Total em estoque: não foi possível calcular')
  await expect(capital(page)).not.toContainText(/Desse total|preço de custo|garantido/)
  for (const nome of [PEDIDOS, PARADOS]) {
    await expect(linha(page, nome)).toContainText('não foi possível calcular')
  }
  await expect(faltas(page)).toContainText('não foi possível calcular')
  await expect(page.getByRole('main')).not.toContainText(/R\$\s0,00|NaN/)
})

for (const [codigo, destino, situacao] of [
  ['dados_nao_carregados', '/arquivos', vazia],
  ['parametros_ausentes', '/parametros', comDados],
] as const) {
  test(`409 ${codigo}: atualiza a situação e leva para ${destino}`, async ({ page }) => {
    await simularParametros(page)
    await page.route(ROTA_VISAO, async (rota) => {
      await simularSituacao(page, situacao) // o que a próxima consulta vai responder
      await rota.fulfill({ status: 409, json: erroApi(codigo) })
    })
    await page.goto('/')
    await expect(page).toHaveURL(destino)
    // A situação nova chegou ao menu.
    await expect(page.getByRole('link', { name: 'Compras', exact: true })).toBeDisabled()
  })
}

test('409 parametros_fora_dos_limites: fica na tela e oferece corrigir', async ({ page }) => {
  await simularParametros(page, gravados({ periodo_revisao_dias: 100000 }))
  await page.route(ROTA_VISAO, (rota) =>
    rota.fulfill({ status: 409, json: erroApi('parametros_fora_dos_limites') }),
  )
  await page.goto('/')
  await expect(page.getByRole('alert')).toContainText('precisa ser corrigido')
  await expect(page).toHaveURL('/')
  await expect(page.getByRole('button', { name: 'Tentar de novo' })).toBeHidden()
  await page.getByRole('link', { name: 'Corrigir parâmetros' }).click()
  await expect(page).toHaveURL('/parametros')
})

for (const { nome, status, mensagem } of [
  { nome: '500', status: 500, mensagem: 'Mensagem da API (erro_interno).' },
  { nome: '409 desconhecido', status: 409, mensagem: 'Mensagem da API (erro_interno).' },
  { nome: 'API desligada', status: 0, mensagem: 'Não foi possível falar com o servidor.' },
]) {
  test(`${nome}: mensagem e "Tentar de novo"`, async ({ page }) => {
    let ligada = false
    await page.route(ROTA_VISAO, (rota) => {
      if (ligada) return rota.fulfill({ json: visaoGeral })
      return status ? rota.fulfill({ status, json: erroApi('erro_interno') }) : rota.abort()
    })
    await page.goto('/')
    await expect(page.getByRole('alert')).toContainText(mensagem)
    await expect(page.getByRole('main')).not.toContainText('R$')

    const tentar = page.getByRole('button', { name: 'Tentar de novo' })
    await tentar.click() // ainda desligada: o foco fica no botão
    await expect(tentar).toBeFocused()

    ligada = true
    await tentar.click()
    await expect(capital(page)).toBeVisible()
    await expect(titulo(page)).toBeFocused()
  })
}

/** Segura a resposta até o teste mandar. */
async function segurar(page: Page, status = 200, corpo: object = visaoGeral) {
  let liberar = () => {}
  const espera = new Promise<void>((ok) => (liberar = ok))
  await page.route(ROTA_VISAO, async (rota) => {
    await espera
    await rota.fulfill({ status, json: corpo }).catch(() => {}) // o pedido pode ter sido cancelado
  })
  return () => liberar()
}

test('resposta lenta: "Calculando...", sem números', async ({ page }) => {
  const liberar = await segurar(page)
  await page.goto('/')
  await expect(page.getByText('Calculando...')).toBeVisible()
  await expect(page.getByRole('main')).not.toContainText(/R\$|\d/)
  liberar()
  await expect(capital(page)).toBeVisible()
  await expect(page.getByText('Calculando...')).toBeHidden()
})

test('sair antes da resposta: o pedido é cancelado e a outra tela não muda', async ({ page }) => {
  await simularParametros(page, gravados())
  // Um 409 atrasado é o caso perigoso: se valesse, levaria para /arquivos.
  const liberar = await segurar(page, 409, erroApi('dados_nao_carregados'))
  let consultas = 0
  page.on('request', (p) => {
    if (p.url().endsWith('/api/situacao')) consultas++
  })
  await page.goto('/')
  await expect(page.getByText('Calculando...')).toBeVisible()
  const cancelado = page.waitForEvent('requestfailed', (p) => p.url().endsWith('/api/visao-geral'))
  await page.getByRole('link', { name: 'Parâmetros', exact: true }).click()
  await cancelado
  liberar()
  await expect(page.getByRole('heading', { name: 'Parâmetros' })).toBeVisible()
  await page.waitForTimeout(300) // tempo para um efeito indevido aparecer
  await expect(page).toHaveURL('/parametros')
  expect(consultas).toBe(1)
})

test('só com o teclado, com foco visível, até cada botão', async ({ page }) => {
  await simularVisao(page)
  await simularRupturas(page)
  await page.goto('/')
  await expect(capital(page)).toBeVisible()
  for (const nome of ['Ver compras', 'Preparar pedidos com IA', 'Ver produtos', 'Ver faltas']) {
    await irAte(page, page.getByRole('main').getByRole('link', { name: nome }))
  }
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL('/ruptura')
})

test.describe('tela de 360px', () => {
  test.use({ viewport: { width: 360, height: 720 } })

  test('não rola para o lado, com valores grandes nem com erro', async ({ page }) => {
    await simularVisao(
      page,
      outraVisao((v) => {
        v.capital_em_estoque.total = 9_999_999_999.99
        v.capital_em_estoque.partes.forEach((p) => (p.capital = 1_999_999_999.99))
        v.capital_em_estoque.itens_novos = { skus: 100000, capital: 9_999_999_999.99 }
        v.estoque_parado.capital_parado = 7_999_999_999.96
        v.estoque_parado.capital_para_decidir = 7_999_999_999.96
        v.compras.agora.valor = 9_999_999_999.99
      }),
    )
    await page.goto('/')
    await expect(capital(page)).toBeVisible()
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)

    await page.route(ROTA_VISAO, (rota) =>
      rota.fulfill({ status: 409, json: erroApi('parametros_fora_dos_limites') }),
    )
    await page.reload()
    await expect(page.getByRole('link', { name: 'Corrigir parâmetros' })).toBeVisible()
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
  })
})

for (const [mudancas, esperado, temBotao] of [
  [{ sugestoes: 5, ja_aprovadas: 2 }, '2 já aprovadas.', true],
  [{ sugestoes: 5, ja_aprovadas: 1 }, '1 já aprovada.', true],
  [{ sugestoes: 0, valor: 0, ja_aprovadas: 1 }, 'a compra de agora já foi aprovada', false],
  [{ sugestoes: 0, valor: 0, ja_aprovadas: 3 }, 'as 3 compras de agora já foram aprovadas', false],
] as const) {
  test(`compras já aprovadas: ${esperado}`, async ({ page }) => {
    await simularVisao(
      page,
      outraVisao((v) => Object.assign(v.compras.agora, mudancas)),
    )
    await page.goto('/')
    await expect(linha(page, PEDIDOS)).toContainText(esperado)
    await expect(linha(page, PEDIDOS).getByRole('link')).toHaveCount(temBotao ? 2 : 0)
  })
}

for (const [quantos, frase] of [
  [1, '1 produto está sem leitura de estoque na data mais recente e ficou fora desta conta.'],
  [3, '3 produtos estão sem leitura de estoque na data mais recente e ficaram fora desta conta.'],
] as const) {
  test(`produtos sem leitura são contados à parte: ${quantos}`, async ({ page }) => {
    await simularVisao(page, outraVisao((v) => (v.capital_em_estoque.skus_sem_leitura = quantos)))
    await page.goto('/')
    await expect(capital(page)).toContainText(frase)
  })
}
