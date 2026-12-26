import { cenario, POR_CLASSE, ROTA_SIMULADOR, simulacao, simularSimulador, todos } from '../apoio/simulador'
import {
  comDados,
  erroApi,
  expect,
  gravados,
  parametros,
  simularParametros,
  simularSituacao,
  test,
  vazia,
} from '../apoio/simular'
import { irAte, sobraLateral } from '../apoio/tela'
import type { Page, Route } from '@playwright/test'
import type { Simulador } from '../../src/tipos/api'

test.beforeEach(async ({ page }) => {
  await simularSituacao(page, { ...comDados, tem_parametros: true })
})

const linhas = (page: Page) =>
  page.getByRole('table', { name: 'Cenários comparados' }).locator('tbody tr')
// Enquanto a simulação é refeita há também o "Calculando...", com o mesmo papel.
const aviso = (page: Page) => page.getByRole('status').filter({ hasText: 'Nível salvo' })
const recomendacao = (page: Page) => page.getByRole('region', { name: /^Recomendado/ })
const confirmacao = (page: Page) => page.getByRole('region', { name: 'Usar este nível?' })
const usar = (page: Page) => recomendacao(page).getByRole('button', { name: 'Usar este nível' })
const botao = (page: Page, nome: string) => page.getByRole('button', { name: nome, exact: true })
const tela = (page: Page) => page.getByRole('main')

const linhasDoEfeito = (page: Page) => confirmacao(page).locator('tbody tr')

/** Valores inventados para o cenário em uso (índice 2) e o de 98% (índice 3). */
function comEfeito(s: Simulador) {
  Object.assign(s.cenarios[2]!.compras_90_dias, {
    dentro_do_orcamento: 1000,
    saldo: 500,
    sugestoes: 10,
    sugestoes_dentro: 8,
  })
  Object.assign(s.cenarios[3]!.compras_90_dias, {
    dentro_do_orcamento: 1400,
    saldo: 100,
    sugestoes: 12,
    sugestoes_dentro: 7,
  })
}

async function abrir(page: Page, mudar: (s: Simulador) => void = () => {}) {
  await simularSimulador(page, () => simulacao(mudar))
  await page.goto('/simulador')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Simulador')
  await expect(page.locator('details')).toBeVisible()
}

/** Grava 98% para todos: a simulação seguinte já vem com o nível novo em uso. */
const depois = () =>
  simulacao((s) => {
    s.cenarios = [
      cenario('uniforme_0.9', todos(0.9)),
      cenario('por_classe', todos(0.98), { ganho_liquido: 5700 }),
      cenario('uniforme_0.98', todos(0.98), { ganho_liquido: 5700 }),
    ]
    s.maior_ganho_liquido.id = 'por_classe'
  })

test('textos do topo, recomendação com o porquê e a tabela na ordem da API', async ({ page }) => {
  await abrir(page)
  await expect(tela(page)).toContainText(
    'Qual nível de serviço adotar? Compare os cenários e, se quiser, use um deles.',
  )
  await expect(tela(page)).toContainText(
    'Nível de serviço é a chance de não faltar produto até a próxima entrega chegar.',
  )
  await expect(recomendacao(page).getByRole('heading')).toHaveText(
    'Recomendado: 98% para todos os produtos.',
  )
  await expect(recomendacao(page)).toContainText(
    /pede R\$\s12\.000,00 a mais no estoque de segurança\. Margem perdida estimada por ano: R\$\s5\.000,00 no nível em uso e R\$\s3\.000,00 no recomendado\./,
  )
  await expect(recomendacao(page)).toContainText(
    'maior ganho estimado entre os comparados, já descontado o custo de manter o estoque extra',
  )
  await expect(tela(page)).toContainText(
    'Ganho estimado por ano: comparado com 90% para todos, já descontado o custo extra.',
  )
  await expect(page.getByRole('columnheader')).toHaveText([
    'Nível de serviço',
    'Capital no estoque de segurança',
    'Custo por ano',
    'Margem perdida por ano (o que se deixaria de ganhar com as vendas perdidas)',
    'Ganho estimado por ano',
    'Aplicar',
  ])
  await expect(linhas(page).locator('.descricao')).toHaveText([
    '90% para todos',
    '95% para todos',
    'Por classe: A 98%, B 95%, C 90%',
    '98% para todos',
    '99% para todos',
  ])
  await expect(linhas(page).nth(2).locator('.marca')).toHaveText('Em uso')
  await expect(linhas(page).nth(3).locator('.marca')).toHaveText('Recomendado')
  await expect(linhas(page).nth(0).getByRole('cell').nth(4)).toHaveText('Base da comparação')
  await expect(linhas(page).nth(1).getByRole('cell').nth(1)).toHaveText(/R\$\s1\.300,00/)
  await expect(linhas(page).nth(4).getByRole('cell').nth(4)).toHaveText(/^R\$\s150,00 a menos$/)
  // Sem botão na linha em uso nem na recomendada, que usa o do destaque.
  await expect(linhas(page).getByRole('button')).toHaveCount(3)
  await expect(linhas(page).nth(2).getByRole('button')).toHaveCount(0)
  await expect(tela(page)).toContainText(
    'O capital é só o do estoque de segurança, não o do estoque todo.',
  )
})

test('"Como a simulação é feita" começa recolhido e lista o que veio da API', async ({ page }) => {
  await abrir(page)
  await expect(page.getByText('Premissa um.')).toBeHidden()
  await page.getByText('Como a simulação é feita').click()
  await expect(page.locator('details li')).toHaveText([
    'Premissa um.',
    'Premissa dois.',
    'Observação da API.',
  ])
})

for (const { nome, capital, margem, texto } of [
  { nome: 'a mais e sobe', capital: 100, margem: 50, texto: /R\$\s100,00 a mais/ },
  { nome: 'a menos e cai', capital: -100, margem: -50, texto: /R\$\s100,00 a menos/ },
  { nome: 'iguais', capital: 0.001, margem: 0, texto: /o mesmo capital/ },
  {
    nome: 'null',
    capital: null,
    margem: null,
    texto: /capital no estoque de segurança: não foi possível calcular/,
  },
]) {
  test(`capital e margem: ${nome}`, async ({ page }) => {
    await abrir(page, (s) => {
      s.cenarios[3]!.total.diferenca_vs_em_uso = {
        capital: capital as number,
        margem_perdida_90d: margem as number,
      }
    })
    await expect(recomendacao(page)).toContainText(texto)
    await expect(recomendacao(page)).not.toContainText('-')
  })
}

test('null na tabela aparece como "não foi possível calcular"', async ({ page }) => {
  await abrir(page, (s) => {
    const vazio = null as unknown as number
    Object.assign(s.cenarios[1]!.total, {
      capital: vazio,
      custo_anual: vazio,
      margem_perdida_ano: vazio,
      ganho_liquido: vazio,
    })
  })
  for (const i of [1, 2, 3, 4]) {
    await expect(linhas(page).nth(1).getByRole('cell').nth(i)).toHaveText(
      'não foi possível calcular',
    )
  }
})

test('recomendado já em uso: diz isso e não há botão principal', async ({ page }) => {
  await abrir(page, (s) => (s.maior_ganho_liquido.id = 'por_classe'))
  await expect(recomendacao(page).getByRole('heading')).toHaveText(
    'Recomendado: manter o nível em uso. Por classe: A 98%, B 95%, C 90%.',
  )
  await expect(recomendacao(page)).toContainText('É o nível em uso')
  await expect(recomendacao(page).getByRole('button')).toHaveCount(0)
  await expect(linhas(page).nth(2).locator('.marca')).toHaveText(['Em uso', 'Recomendado'])
  await expect(linhas(page).getByRole('button')).toHaveCount(4)
})

test('por classe igual a um uniforme: uma linha só, "Em uso"', async ({ page }) => {
  await abrir(page, (s) => (s.cenarios[2]!.niveis = todos(0.95)))
  await expect(linhas(page).locator('.descricao')).toHaveText([
    '90% para todos',
    '95% para todos',
    '98% para todos',
    '99% para todos',
  ])
  await expect(linhas(page).nth(1).locator('.marca')).toHaveText('Em uso')
  await expect(linhas(page).nth(1).getByRole('button')).toHaveCount(0)
})

test('recomendado igual ao uniforme que é o em uso', async ({ page }) => {
  await abrir(page, (s) => (s.cenarios[2]!.niveis = todos(0.98)))
  await expect(recomendacao(page).getByRole('heading')).toHaveText(
    'Recomendado: 98% para todos os produtos.',
  )
  await expect(recomendacao(page)).toContainText('É o nível em uso')
  await expect(recomendacao(page).getByRole('button')).toHaveCount(0)
})

test('recomendado é o próprio 90%: nenhum outro teve ganho maior', async ({ page }) => {
  await abrir(page, (s) => (s.maior_ganho_liquido.id = 'uniforme_0.9'))
  await expect(recomendacao(page)).toContainText(
    'Nenhum dos outros cenários comparados teve ganho estimado maior.',
  )
  await expect(recomendacao(page)).not.toContainText('É o cenário com o maior')
  await expect(linhas(page).nth(0).getByRole('cell').nth(4)).toHaveText('Base da comparação')
  await expect(usar(page)).toBeVisible()
})

test('nenhum produto avaliado: explica e não recomenda', async ({ page }) => {
  await abrir(page, (s) => (s.skus_avaliados = 0))
  await expect(tela(page)).toContainText('Não há dados suficientes para comparar os níveis')
  await expect(tela(page)).not.toContainText('Recomendado')
  await expect(page.getByRole('table')).toHaveCount(0)
  await expect(tela(page).getByRole('button')).toHaveCount(0)
})

test('confirmação mostra os níveis; cancelar não grava e devolve o foco', async ({ page }) => {
  // Sem simular /api/parametros: qualquer pedido faz o teste falhar.
  await abrir(page)
  await usar(page).click()
  await expect(linhasDoEfeito(page).first().getByRole('cell')).toHaveText([
    'Por classe: A 98%, B 95%, C 90%',
    '98% para todos',
    'muda o nível',
  ])
  await expect(confirmacao(page)).toContainText(
    'As compras serão recalculadas. Pedidos para revisar precisarão ser preparados de novo.',
  )
  await botao(page, 'Cancelar').click()
  await expect(confirmacao(page)).toHaveCount(0)
  await expect(usar(page)).toBeFocused()
})

test('tabela do efeito: atual, novo e diferença em palavras', async ({ page }) => {
  await abrir(page, comEfeito)
  await usar(page).click()
  await expect(confirmacao(page).getByRole('columnheader')).toHaveText([
    'O que muda',
    'Atual',
    'Novo',
    'Diferença',
  ])
  await expect(linhasDoEfeito(page).getByRole('rowheader')).toHaveText([
    'Nível de serviço',
    'Compras dentro do orçamento em 90 dias',
    'Saldo do orçamento',
    'Compras fora do orçamento (quantidade)',
    'Capital no estoque de segurança',
    'Margem perdida estimada por ano',
  ])
  const esperado = [
    [/R\$\s1\.000,00/, /R\$\s1\.400,00/, /^R\$\s400,00 a mais$/],
    [/R\$\s500,00/, /R\$\s100,00/, /^R\$\s400,00 a menos$/],
    ['2', '5', '3 a mais'],
    [/R\$\s1\.500,00/, /R\$\s1\.900,00/, /^R\$\s400,00 a mais$/],
    [/R\$\s5\.000,00/, /R\$\s3\.000,00/, /^R\$\s2\.000,00 a menos$/],
  ]
  for (const [i, celulas] of esperado.entries()) {
    await expect(linhasDoEfeito(page).nth(i + 1).getByRole('cell')).toHaveText(celulas)
  }
  await expect(confirmacao(page)).toContainText('dinheiro parado em estoque')
  await expect(confirmacao(page)).toContainText('dinheiro a gastar nos próximos 90 dias')
})

test('tabela do efeito: igual não muda, e sem valor não vira zero', async ({ page }) => {
  await abrir(page, (s) => {
    s.cenarios[3]!.total.capital = null as unknown as number
  })
  await usar(page).click()
  await expect(linhasDoEfeito(page).nth(2).getByRole('cell').nth(2)).toHaveText('não muda')
  await expect(linhasDoEfeito(page).nth(4).getByRole('cell').nth(2)).toHaveText(
    'não foi possível calcular',
  )
})

test('gravar envia tudo como veio, mudando só nivel_servico; refaz e oferece Compras', async ({
  page,
}) => {
  const atual = gravados({
    orcamento_90_dias: 250000.555,
    custo_capital_ano: 0.1235,
    custo_armazenagem_mes: 0.0001,
    campanhas: [{ nome: 'Natal', inicio: '2026-11-20', fim: '2026-12-24' }],
  })
  const enviados = await simularParametros(page, atual)
  let gravou = false
  await page.route(ROTA_SIMULADOR, (rota) =>
    rota.fulfill({ json: gravou ? depois() : simulacao() }),
  )
  await page.goto('/simulador')
  await botao(page, 'Usar este nível: 95% para todos').click()
  gravou = true
  await botao(page, 'Aplicar e recalcular').click()

  await expect(aviso(page)).toContainText('Nível salvo: 95% para todos.')
  await expect(aviso(page)).toBeFocused()
  await expect(linhas(page).nth(1).locator('.marca')).toHaveText(['Em uso', 'Recomendado'])
  const { definidos: _, ...resto } = atual
  expect(enviados).toStrictEqual([{ ...resto, nivel_servico: todos(0.95) }])
  await expect(page.getByRole('link', { name: 'Ver as compras' })).toHaveAttribute(
    'href',
    '/compras',
  )
})

test('dois cliques geram uma só chamada, com o botão desligado durante o envio', async ({
  page,
}) => {
  let liberar = () => {}
  const espera = new Promise<void>((ok) => (liberar = ok))
  const enviados = await simularParametros(page, gravados(), async (rota) => {
    await espera
    await rota.fulfill({ json: gravados() })
  })
  await abrir(page)
  await usar(page).click()
  await botao(page, 'Aplicar e recalcular').dblclick()
  await expect(botao(page, 'Salvando...')).toBeDisabled()
  await expect(botao(page, 'Cancelar')).toBeDisabled()
  await expect(usar(page)).toBeDisabled()
  liberar()
  await expect(aviso(page)).toContainText('Nível salvo')
  expect(enviados).toHaveLength(1)
})

for (const { nome, status, codigo, frase, link } of [
  { nome: '403', status: 403, codigo: 'origem_nao_permitida', frase: 'O nível não foi salvo.', link: 0 },
  { nome: '409', status: 409, codigo: 'envio_em_andamento', frase: 'O nível não foi salvo.', link: 1 },
  { nome: '422', status: 422, codigo: 'entrada_invalida', frase: 'O nível não foi salvo.', link: 1 },
  { nome: '500', status: 500, codigo: 'erro_interno', frase: 'O nível não foi salvo.', link: 0 },
  { nome: 'API desligada no envio', status: 0, codigo: '', frase: 'Não deu para confirmar se o nível foi salvo.', link: 1 },
]) {
  test(`gravar falha, ${nome}: nada muda na tela`, async ({ page }) => {
    await simularParametros(page, gravados(), (rota) =>
      status ? rota.fulfill({ status, json: erroApi(codigo) }) : rota.abort(),
    )
    const pedidos = await simularSimulador(page)
    await page.goto('/simulador')
    await usar(page).click()
    await botao(page, 'Aplicar e recalcular').click()
    await expect(page.getByRole('alert')).toContainText(frase)
    await expect(page.getByRole('alert')).toContainText(
      status ? `Mensagem da API (${codigo}).` : 'Não foi possível falar com o servidor.',
    )
    await expect(page.getByRole('link', { name: 'Conferir em Parâmetros' })).toHaveCount(link)
    await expect(linhas(page).nth(2).locator('.marca')).toHaveText('Em uso')
    await expect(botao(page, 'Aplicar e recalcular')).toBeEnabled()
    await expect(aviso(page)).toHaveCount(0)
    expect(pedidos).toHaveLength(1)
  })
}

for (const { nome, responder } of [
  { nome: 'API desligada', responder: (r: Route) => r.abort() },
  { nome: '500', responder: (r: Route) => r.fulfill({ status: 500, json: erroApi('erro_interno') }) },
  { nome: 'sem nada gravado', responder: (r: Route) => r.fulfill({ json: { definidos: false } }) },
]) {
  test(`falha ao ler os parâmetros (${nome}): não grava`, async ({ page }) => {
    const metodos: string[] = []
    await page.route(
      (url) => url.pathname === '/api/parametros',
      (rota) => {
        metodos.push(rota.request().method())
        return responder(rota)
      },
    )
    await abrir(page)
    await usar(page).click()
    await botao(page, 'Aplicar e recalcular').click()
    await expect(page.getByRole('alert')).toContainText('O nível não foi salvo.')
    expect(metodos).toEqual(['GET'])
  })
}

test('grava e a nova simulação falha: o nível foi salvo, sem números antigos', async ({ page }) => {
  await simularParametros(page, gravados(parametros))
  let chamadas = 0
  await page.route(ROTA_SIMULADOR, (rota) => {
    chamadas++
    if (chamadas === 2) return rota.fulfill({ status: 500, json: erroApi('erro_interno') })
    return rota.fulfill({ json: chamadas === 1 ? simulacao() : depois() })
  })
  await page.goto('/simulador')
  await usar(page).click()
  await botao(page, 'Aplicar e recalcular').click()
  await expect(aviso(page)).toContainText('Nível salvo: 98% para todos.')
  await expect(aviso(page)).toContainText(
    'Não foi possível refazer a simulação. O nível continua salvo.',
  )
  await expect(page.getByRole('table')).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Ver as compras' })).toBeVisible()
  await botao(page, 'Tentar de novo').click()
  await expect(aviso(page)).toContainText('A simulação foi refeita.')
  await expect(linhas(page).nth(1).locator('.marca')).toHaveText(['Em uso', 'Recomendado'])
})

test('sair enquanto os parâmetros são lidos: nada é gravado', async ({ page }) => {
  let liberar = () => {}
  const espera = new Promise<void>((ok) => (liberar = ok))
  const metodos: string[] = []
  await page.route(
    (url) => url.pathname === '/api/parametros',
    async (rota) => {
      metodos.push(rota.request().method())
      await espera
      await rota.fulfill({ json: gravados() }).catch(() => {})
    },
  )
  await abrir(page)
  await usar(page).click()
  await botao(page, 'Aplicar e recalcular').click()
  await page.getByRole('link', { name: 'Arquivos', exact: true }).click()
  await expect(page).toHaveURL('/arquivos')
  liberar()
  await page.waitForTimeout(300)
  expect(metodos).toEqual(['GET'])
})

test('sair antes da resposta da simulação não traz a tela de volta', async ({ page }) => {
  let liberar = () => {}
  const espera = new Promise<void>((ok) => (liberar = ok))
  await page.route(ROTA_SIMULADOR, async (rota) => {
    await espera
    await rota.fulfill({ status: 409, json: erroApi('parametros_ausentes') }).catch(() => {})
  })
  await page.goto('/simulador')
  await expect(page.getByText('Calculando...')).toBeVisible()
  await page.getByRole('link', { name: 'Arquivos', exact: true }).click()
  liberar()
  await page.waitForTimeout(300)
  await expect(page).toHaveURL('/arquivos')
})

for (const [codigo, destino, situacao] of [
  ['dados_nao_carregados', '/arquivos', vazia],
  ['parametros_ausentes', '/parametros', comDados],
] as const) {
  test(`409 ${codigo}: leva para ${destino}`, async ({ page }) => {
    await simularParametros(page)
    await page.route(ROTA_SIMULADOR, async (rota) => {
      await simularSituacao(page, situacao)
      await rota.fulfill({ status: 409, json: erroApi(codigo) })
    })
    await page.goto('/simulador')
    await expect(page).toHaveURL(destino)
  })
}

test('409 parametros_fora_dos_limites: fica e oferece corrigir', async ({ page }) => {
  await page.route(ROTA_SIMULADOR, (rota) =>
    rota.fulfill({ status: 409, json: erroApi('parametros_fora_dos_limites') }),
  )
  await page.goto('/simulador')
  await expect(page.getByRole('link', { name: 'Corrigir parâmetros' })).toBeVisible()
})

for (const { nome, status, mensagem } of [
  { nome: '500', status: 500, mensagem: 'Mensagem da API (erro_interno).' },
  { nome: 'API desligada', status: 0, mensagem: 'Não foi possível falar com o servidor.' },
]) {
  test(`simulação, ${nome}: mensagem e "Tentar de novo"`, async ({ page }) => {
    let ligada = false
    await page.route(ROTA_SIMULADOR, (rota) => {
      if (ligada) return rota.fulfill({ json: simulacao() })
      return status ? rota.fulfill({ status, json: erroApi('erro_interno') }) : rota.abort()
    })
    await page.goto('/simulador')
    await expect(page.getByRole('alert')).toContainText(mensagem)
    ligada = true
    await botao(page, 'Tentar de novo').click()
    await expect(recomendacao(page)).toBeVisible()
  })
}

test('tudo pelo teclado, com Esc para cancelar', async ({ page }) => {
  const enviados = await simularParametros(page, gravados())
  await abrir(page)
  await irAte(page, usar(page))
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { name: 'Usar este nível?' })).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(usar(page)).toBeFocused()

  await irAte(page, botao(page, 'Usar este nível: 99% para todos'))
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { name: 'Usar este nível?' })).toBeFocused()
  await irAte(page, botao(page, 'Aplicar e recalcular'))
  await page.keyboard.press('Enter')
  await expect(aviso(page)).toBeFocused()
  expect(enviados[0]!.nivel_servico).toEqual(todos(0.99))
  await irAte(page, page.getByRole('link', { name: 'Ver as compras' }))
  await irAte(page, page.locator('summary'))
  await page.keyboard.press('Enter')
  await expect(page.getByText('Premissa um.')).toBeVisible()
})

test.describe('tela de 360px', () => {
  test.use({ viewport: { width: 360, height: 720 } })

  test('cada cenário vira um bloco, sem rolar para o lado', async ({ page }) => {
    await abrir(page, (s) => {
      s.cenarios[2]!.niveis = { ...POR_CLASSE, A: 0.999 }
      s.cenarios[4]!.total.capital = 9_999_999_999.99
      s.cenarios[4]!.total.ganho_liquido = -9_999_999_999.99
    })
    await expect(linhas(page).first()).toHaveCSS('display', 'block')
    await usar(page).click()
    await expect(linhasDoEfeito(page).first()).toHaveCSS('display', 'block')
    await page.getByText('Como a simulação é feita').click()
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
  })
})

test('sem a margem de um dos cenários, o destaque não vira zero', async ({ page }) => {
  await abrir(page, (s) => {
    s.cenarios[3]!.total.margem_perdida_ano = null as unknown as number
  })
  await expect(recomendacao(page)).toContainText('e não foi possível calcular no recomendado.')
})
