import { item, parado, ROTA_DECISAO, ROTA_PARADO, simularParado } from '../apoio/parado'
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
import { ficha, simularFicha } from '../apoio/sku'
import { irAte, sobraLateral } from '../apoio/tela'
import type { Page } from '@playwright/test'

test.beforeEach(async ({ page }) => {
  await simularSituacao(page, { ...comDados, tem_parametros: true })
})

const aba = (page: Page, nome: string) => page.getByRole('tab', { name: new RegExp(`^${nome} \\(`) })
const itens = (page: Page) => page.getByRole('list', { name: 'Produtos parados' }).locator('> li')
const nomes = (page: Page) => page.getByRole('tabpanel').getByRole('heading', { level: 2 })
const botao = (page: Page, nome: string) => page.getByRole('button', { name: nome, exact: true })
const decidirEm = (page: Page, produto = 'Produto fictício') => botao(page, `Decidir: ${produto}`)
const opcao = (page: Page, nome: string) => page.getByRole('radio', { name: nome })
const observacao = (page: Page) => page.getByRole('textbox', { name: 'Observação (opcional)' })
const salvar = (page: Page) => botao(page, 'Salvar decisão')
const confirmacao = (page: Page) => page.locator('.confirmacao')
const dialogo = (page: Page) => page.getByRole('alertdialog')

async function abrir(page: Page, lista = [item()]) {
  const api = await simularParado(page, lista)
  await page.goto('/estoque-parado')
  await expect(page.getByRole('tablist')).toBeVisible()
  return api
}

const dois = () => [
  item({ sku: 'A', descricao: 'Alfa', capital: 500 }),
  item({ sku: 'B', descricao: 'Beta', capital: 400 }),
]

test('topo com o valor sem decisão, abas e ordem por capital', async ({ page }) => {
  const api = await abrir(page, [
    item({ sku: 'C', descricao: 'Menor', capital: 10 }),
    item({ sku: 'B', descricao: 'Empate B', capital: 900, decisao: 'em_analise' }),
    item({ sku: 'D', descricao: 'Feito', decisao: 'decidido', observacao_decisao: 'Liquidado' }),
    item({ sku: 'A', descricao: 'Empate A', capital: 900 }),
  ])
  await expect(page.getByRole('main')).toContainText('Capital parado: R$ 98.765,43.')
  await expect(page.getByRole('main')).toContainText(
    'Ainda sem decisão: R$ 55.555,55. Manter custa R$ 12.345,67 por ano.',
  )
  await expect(page.getByRole('main')).toContainText(/Desse total, R\$\s1,00 são excedente: /)
  await expect(page.getByRole('tab')).toHaveText(['Para decidir (3)', 'Decididos (1)'])
  await expect(aba(page, 'Para decidir')).toHaveAttribute('aria-selected', 'true')
  await expect(nomes(page)).toHaveText(['Empate A', 'Empate B', 'Menor'])
  // Só "em análise" ganha etiqueta; pendente não diz nada.
  await expect(itens(page).nth(1).locator('.etiqueta')).toHaveText('Em análise')
  await expect(itens(page).locator('.etiqueta')).toHaveCount(1)
  await expect(itens(page).nth(0)).not.toContainText(/Decisão|Pendente/)
  await expect(decidirEm(page, 'Empate A')).toBeVisible()
  await aba(page, 'Decididos').click()
  await expect(nomes(page)).toHaveText(['Feito'])
  await expect(itens(page)).toContainText('Observação: Liquidado')
  await expect(itens(page).locator('.etiqueta')).toHaveCount(0)
  await expect(itens(page)).not.toContainText('Decisão')
  await expect(botao(page, 'Alterar: Feito')).toBeVisible()
  expect(api.consultas).toEqual(['', '?decisao=para_decidir'])
})

for (const largura of [1280, 360]) {
  test(`a ajuda fica ao lado de "Capital parado" em ${largura}px`, async ({ page }) => {
    await page.setViewportSize({ width: largura, height: 800 })
    await abrir(page)
    const texto = (await page.getByText(/^\s*Capital parado: R\$\s98/).boundingBox())!
    const ajuda = (await botao(page, 'O que é capital parado?').boundingBox())!
    const meio = ajuda.y + ajuda.height / 2
    expect(meio).toBeGreaterThan(texto.y)
    expect(meio).toBeLessThan(texto.y + texto.height)
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
  })
}

test('excedente vazio no resumo: sem a frase', async ({ page }) => {
  await simularParado(page, [item()], (e) => (e.totais.excedente_total = null as never))
  await page.goto('/estoque-parado')
  await expect(page.getByRole('tablist')).toBeVisible()
  await expect(page.getByRole('main')).toContainText('Capital parado: R$ 98.765,43.')
  await expect(page.getByRole('main')).not.toContainText('Desse total')
})

test('nada parado: sem valor e sem frase do excedente', async ({ page }) => {
  await abrir(page, [])
  await expect(page.getByRole('main')).toContainText('Nada parado no momento.')
  await expect(page.getByRole('main')).not.toContainText(/Desse total|Capital parado:/)
})

test('cada motivo e ação, cobertura, item novo e códigos desconhecidos', async ({ page }) => {
  const erros: string[] = []
  page.on('pageerror', (e) => erros.push(e.message))
  await abrir(page, [
    item({ sku: 'A', motivo: 'descontinuado_com_estoque', capital: 5 }),
    item({ sku: 'B', capital: 4, item_novo: true }),
    item({
      sku: 'C',
      motivo: 'cobertura_acima_do_limite',
      cobertura_dias: 240.4,
      acao_sugerida: 'pausar_compras_e_avaliar_promocao',
      capital: 3,
    }),
    item({ sku: 'D', motivo: 'cobertura_acima_do_limite', capital: 2 }),
    item({
      sku: 'E',
      motivo: 'motivo_novo' as never,
      acao_sugerida: 'acao_nova' as never,
      decisao: 'decisao_nova' as never,
      capital: 1,
    }),
  ])
  await expect(itens(page).nth(0)).toContainText('Descontinuado com estoque')
  await expect(itens(page).nth(0)).toContainText(/Ação sugerida\s*Liquidar/)
  await expect(itens(page).nth(0)).toContainText(/Custo por ano\s*R\$\s240,00/)
  await expect(itens(page).nth(0)).toContainText('A · Fornecedor F01')
  await expect(itens(page).nth(1)).toContainText('Sem venda há 90 dias ou mais')
  await expect(itens(page).nth(1)).toContainText('Produto novo: pode ainda não ter tido tempo')
  await expect(itens(page).nth(0)).not.toContainText('Produto novo')
  await expect(itens(page).nth(2)).toContainText(
    'Estoque para muitos dias (240 dias)',
  )
  await expect(itens(page).nth(2)).toContainText('Pausar compras e avaliar promoção')
  await expect(itens(page).nth(3)).not.toContainText('dias)')
  for (const codigo of ['motivo_novo', 'acao_nova', 'decisao_nova']) {
    await expect(itens(page).nth(4)).toContainText(codigo)
  }
  expect(erros).toEqual([])
})

test('decidir: dados, nada marcado, aviso de preço abaixo do custo', async ({ page }) => {
  await abrir(page, [
    item({ abaixo_do_custo: true, preco_minimo: 20, excedente_unidades: 35.5 }),
  ])
  await decidirEm(page).click()
  const form = page.locator('form')
  await expect(form).toContainText(/Estoque atual\s*40 un/)
  await expect(form).toContainText(/Excedente em unidades\s*35,5 un/)
  await expect(form).toContainText(/Excedente em reais\s*R\$\s1\.000,00/)
  await expect(form).toContainText(/Última venda\s*22\/03\/2026 \(há 100 dias\)/)
  await expect(form).toContainText(/Custo unitário\s*R\$\s25,00/)
  await expect(form).toContainText(/Preço de venda\s*R\$\s50,00/)
  await expect(form).toContainText(/Preço mínimo com o desconto máximo\s*R\$\s20,00/)
  await expect(form).toContainText('Com o desconto máximo, o preço fica abaixo do custo.')
  await expect(form).toContainText('Escreva o que foi decidido. Ex.: liquidar com desconto, devolver ao fornecedor ou parar de comprar.')
  await expect(form.getByRole('radio', { checked: true })).toHaveCount(0)
  await expect(opcao(page, 'Pendente')).toBeFocused()
  await salvar(page).click()
  await expect(form.getByRole('alert')).toContainText('Escolha uma opção.')
})

for (const { caso, mudancas, marcada, acao } of [
  { caso: 'em análise', mudancas: { decisao: 'em_analise' }, marcada: 'Em análise', acao: 'Decidir' },
  { caso: 'decidido', mudancas: { decisao: 'decidido' }, marcada: 'Decidido', acao: 'Alterar' },
  {
    caso: 'pendente com observação',
    mudancas: { observacao_decisao: 'ver depois' },
    marcada: 'Pendente',
    acao: 'Decidir',
  },
  { caso: 'pendente sem observação', mudancas: {}, marcada: null, acao: 'Decidir' },
] as const) {
  test(`ao abrir, ${caso}: ${marcada ?? 'nada'} marcado; fechar sem mudar não pergunta`, async ({
    page,
  }) => {
    await abrir(page, [item(mudancas), item({ sku: 'B', descricao: 'Beta', decisao: mudancas.decisao })])
    if (acao === 'Alterar') await aba(page, 'Decididos').click()
    await botao(page, `${acao}: Produto fictício`).click()
    if (marcada) await expect(opcao(page, marcada)).toBeChecked()
    else await expect(page.getByRole('radio', { checked: true })).toHaveCount(0)
    await botao(page, `${acao}: Beta`).click() // outro item, sem perguntar
    await aba(page, acao === 'Alterar' ? 'Para decidir' : 'Decididos').click()
    await expect(dialogo(page)).toHaveCount(0)
    await expect(page.locator('form')).toHaveCount(0)
  })
}

test('mudar só a observação: pergunta antes de sair e salva com a mesma situação', async ({
  page,
}) => {
  const api = await abrir(page, [item({ decisao: 'em_analise', observacao_decisao: 'antes' })])
  await decidirEm(page).click()
  await observacao(page).fill('depois')
  await aba(page, 'Decididos').click()
  await botao(page, 'Continuar preenchendo').click()
  await salvar(page).click()
  await expect(confirmacao(page)).toHaveText('Decisão salva.')
  expect(api.enviados[0]!.corpo).toEqual({ status: 'em_analise', observacao: 'depois' })
})

test('mudar só a situação pergunta; voltar ao que estava, não', async ({ page }) => {
  await abrir(page, [item({ decisao: 'em_analise' })])
  await decidirEm(page).click()
  await opcao(page, 'Decidido').check()
  await aba(page, 'Decididos').click()
  await botao(page, 'Continuar preenchendo').click()
  await opcao(page, 'Em análise').check()
  await aba(page, 'Decididos').click()
  await expect(dialogo(page)).toHaveCount(0)
})

test('sem atualizar a lista, reabrir mostra o que foi salvo', async ({ page }) => {
  await simularParado(page)
  let falhar = false
  await page.route(ROTA_PARADO, (rota) => (falhar ? rota.abort() : rota.fallback()))
  await page.goto('/estoque-parado')
  await decidirEm(page).click()
  await opcao(page, 'Em análise').check()
  await observacao(page).fill('salvo agora')
  falhar = true
  await salvar(page).click()
  await expect(page.locator('.desatualizada')).toBeVisible()
  await decidirEm(page).click()
  await expect(opcao(page, 'Em análise')).toBeChecked()
  await expect(observacao(page)).toHaveValue('salvo agora')
})

test('null nunca vira zero; sem venda registrada', async ({ page }) => {
  await abrir(page, [
    item({
      capital: null as never,
      custo_anual_manter: null as never,
      excedente_unidades: null as never,
      excedente_valor: null as never,
      preco_minimo: null as never,
      ultima_venda: null,
      dias_sem_venda: null,
    }),
  ])
  await decidirEm(page).click()
  const nao = 'não foi possível calcular'
  await expect(itens(page)).toContainText(new RegExp(`Capital parado\\s*${nao}`))
  await expect(itens(page)).toContainText(new RegExp(`Custo por ano\\s*${nao}`))
  await expect(itens(page)).toContainText(new RegExp(`Excedente em reais\\s*${nao}`))
  await expect(itens(page)).toContainText(/Última venda\s*sem venda registrada/)
  await expect(itens(page)).not.toContainText(/R\$\s0,00|NaN|null/)
})

test('salvar em análise: fica na aba, foco no botão do item, consulta de novo', async ({ page }) => {
  const api = await abrir(page)
  await decidirEm(page).click()
  await opcao(page, 'Em análise').check()
  await salvar(page).click()
  await expect(confirmacao(page)).toHaveText('Decisão salva.')
  await expect(itens(page).locator('.etiqueta')).toHaveText('Em análise')
  await expect(decidirEm(page)).toBeFocused()
  await expect(page.locator('form')).toHaveCount(0)
  expect(api.enviados).toEqual([{ sku: 'SKU-001', corpo: { status: 'em_analise', observacao: '' } }])
  expect(api.consultas).toHaveLength(4)
})

test('salvar decidido: diz para onde foi, foco na mensagem; HTML é só texto', async ({ page }) => {
  await abrir(page, dois())
  const codigo = '<img src=x onerror="window.invadiu=1"><b>negrito</b>\nsegunda linha'
  await decidirEm(page, 'Alfa').click()
  await opcao(page, 'Decidido').check()
  await observacao(page).fill(codigo)
  await salvar(page).click()
  await expect(confirmacao(page)).toHaveText('Decisão salva. "Alfa" foi para "Decididos".')
  await expect(confirmacao(page)).toBeFocused()
  await expect(page.getByRole('tab')).toHaveText(['Para decidir (1)', 'Decididos (1)'])
  await expect(nomes(page)).toHaveText(['Beta'])
  await aba(page, 'Decididos').click()
  await expect(itens(page).locator('.observacao')).toContainText('<b>negrito</b>')
  await expect(itens(page).locator('b, img')).toHaveCount(0)
  expect(await page.evaluate(() => (window as { invadiu?: number }).invadiu)).toBeUndefined()

  // Ao alterar: a situação e a observação gravadas vêm preenchidas.
  await botao(page, 'Alterar: Alfa').click()
  await expect(opcao(page, 'Decidido')).toBeChecked()
  await expect(opcao(page, 'Decidido')).toBeFocused()
  await expect(observacao(page)).toHaveValue(codigo)
  await opcao(page, 'Pendente').check()
  await salvar(page).click()
  await expect(confirmacao(page)).toContainText('foi para "Para decidir"')
  await expect(page.getByRole('tabpanel')).toContainText('Nenhum produto decidido ainda.')
})

test('observação: 2000 caracteres passam, 2001 não', async ({ page }) => {
  const api = await abrir(page)
  await decidirEm(page).click()
  await opcao(page, 'Decidido').check()
  await observacao(page).fill('a'.repeat(2001))
  await expect(page.locator('form')).toContainText('Erro: 2.001 de 2.000 caracteres.')
  await salvar(page).click()
  await expect(observacao(page)).toBeFocused()
  await expect(observacao(page)).toHaveAttribute('aria-invalid', 'true')
  expect(api.enviados).toEqual([])
  // Um emoji conta um, como no servidor.
  await observacao(page).fill('😀' + 'a'.repeat(1999))
  await expect(page.locator('form')).toContainText('2.000 de 2.000 caracteres.')
  await salvar(page).click()
  await expect(confirmacao(page)).toBeVisible()
  expect([...api.enviados[0]!.corpo.observacao]).toHaveLength(2000)
})

test('durante o envio: "Salvando...", e dois cliques são uma chamada', async ({ page }) => {
  await simularParado(page)
  let chamadas = 0
  let liberar = () => {}
  const espera = new Promise<void>((ok) => (liberar = ok))
  await page.route(ROTA_DECISAO, async (rota) => {
    chamadas++
    await espera
    await rota.fulfill({ json: { sku: 'SKU-001', status: 'pendente', observacao: '' } })
  })
  await page.goto('/estoque-parado')
  await decidirEm(page).click()
  await opcao(page, 'Pendente').check()
  await salvar(page).dblclick()
  await expect(botao(page, 'Salvando...')).toBeDisabled()
  await expect(botao(page, 'Cancelar')).toBeDisabled()
  await aba(page, 'Decididos').click() // não troca no meio do envio
  await expect(aba(page, 'Para decidir')).toHaveAttribute('aria-selected', 'true')
  liberar()
  await expect(confirmacao(page)).toBeVisible()
  expect(chamadas).toBe(1)
})

for (const { nome, status, codigo, textos } of [
  { nome: '403', status: 403, codigo: 'origem_nao_permitida', textos: ['http://localhost:5173'] },
  {
    nome: '404',
    status: 404,
    codigo: 'sku_nao_encontrado',
    textos: ['Mensagem da API (sku_nao_encontrado).', 'Atualizar a lista'],
  },
  {
    nome: '404 de rota (barra no código)',
    status: 404,
    codigo: 'nao_encontrado',
    textos: ['não aceita salvar códigos com barra'],
  },
  {
    nome: '409',
    status: 409,
    codigo: 'dados_nao_carregados',
    textos: ['Mensagem da API (dados_nao_carregados).', 'Enviar arquivos'],
  },
  { nome: '500', status: 500, codigo: 'erro_interno', textos: ['Nada foi salvo.'] },
  { nome: 'API desligada', status: 0, codigo: '', textos: ['Não deu para confirmar'] },
  {
    nome: '422',
    status: 422,
    codigo: 'entrada_invalida',
    textos: ['O servidor recusou: a observação tem caracteres invisíveis.'],
  },
]) {
  test(`erro ${nome} ao salvar: mantém o digitado`, async ({ page }) => {
    await simularParado(page)
    await page.route(ROTA_DECISAO, (rota) => {
      if (!status) return rota.abort()
      const corpo = erroApi(codigo)
      const detalhes = [
        { campo: 'observacao', motivo: 'Value error, a observação tem caracteres invisíveis' },
      ]
      return rota.fulfill({ status, json: status === 422 ? { ...corpo, detalhes } : corpo })
    })
    await page.goto('/estoque-parado')
    await decidirEm(page).click()
    await opcao(page, 'Decidido').check()
    await observacao(page).fill('meu texto')
    await salvar(page).click()
    const falha = page.locator('.falha')
    for (const texto of textos) await expect(falha).toContainText(texto)
    await expect(falha).toBeFocused()
    await expect(observacao(page)).toHaveValue('meu texto')
    await expect(opcao(page, 'Decidido')).toBeChecked()
    await expect(salvar(page)).toBeEnabled()
    await expect(confirmacao(page)).toHaveCount(0)
    await expect(page).toHaveURL('/estoque-parado')
  })
}

test('salvou mas a consulta falhou: diz isso e oferece atualizar', async ({ page }) => {
  const lista = dois()
  const api = await simularParado(page, lista)
  let falhar = false
  await page.route(ROTA_PARADO, (rota) =>
    falhar ? rota.fulfill({ status: 500, json: erroApi('erro_interno') }) : rota.fallback(),
  )
  await page.goto('/estoque-parado')
  await decidirEm(page, 'Alfa').click()
  await opcao(page, 'Decidido').check()
  falhar = true
  await salvar(page).click()
  const aviso = page.locator('.desatualizada')
  await expect(aviso).toContainText('A decisão foi salva, mas a lista não foi atualizada.')
  await expect(nomes(page)).toHaveText(['Alfa', 'Beta']) // a lista antiga continua
  await botao(page, 'Atualizar a lista').click() // ainda falha
  await expect(botao(page, 'Atualizar a lista')).toBeFocused()
  falhar = false
  await botao(page, 'Atualizar a lista').click()
  await expect(aviso).toBeHidden()
  await expect(nomes(page)).toHaveText(['Beta'])
  expect(api.enviados).toHaveLength(1)
})

test('a lista não some enquanto atualiza', async ({ page }) => {
  await simularParado(page)
  let segurar = false
  let liberar = () => {}
  const espera = new Promise<void>((ok) => (liberar = ok))
  await page.route(ROTA_PARADO, async (rota) => {
    if (segurar) await espera
    await rota.fallback()
  })
  await page.goto('/estoque-parado')
  await decidirEm(page).click()
  await opcao(page, 'Pendente').check()
  segurar = true
  await salvar(page).click()
  await expect(confirmacao(page)).toBeVisible()
  await expect(itens(page)).toHaveCount(1)
  await expect(page.getByText('Calculando...')).toBeHidden()
  liberar()
})

test.describe('texto não salvo', () => {
  async function preencher(page: Page) {
    await abrir(page, dois())
    await decidirEm(page, 'Alfa').click()
    await observacao(page).fill('rascunho')
  }

  test('trocar de item pede confirmação', async ({ page }) => {
    await preencher(page)
    await decidirEm(page, 'Beta').click()
    await expect(botao(page, 'Continuar preenchendo')).toBeFocused()
    await botao(page, 'Continuar preenchendo').click()
    await expect(observacao(page)).toHaveValue('rascunho')
    await decidirEm(page, 'Beta').click()
    await botao(page, 'Descartar').click()
    await expect(itens(page).nth(1).locator('form')).toBeVisible()
    await expect(observacao(page)).toHaveValue('')
  })

  test('trocar de aba pede confirmação, por clique e teclado', async ({ page }) => {
    await preencher(page)
    await aba(page, 'Decididos').click()
    await botao(page, 'Continuar preenchendo').click()
    await expect(aba(page, 'Para decidir')).toHaveAttribute('aria-selected', 'true')
    await expect(observacao(page)).toHaveValue('rascunho')
    await aba(page, 'Para decidir').focus()
    await page.keyboard.press('ArrowRight')
    await botao(page, 'Descartar').click()
    await expect(aba(page, 'Decididos')).toHaveAttribute('aria-selected', 'true')
    await expect(aba(page, 'Decididos')).toBeFocused()
    await expect(page).toHaveURL('/estoque-parado?aba=decididos')
  })

  test('trocar de tela e ir para a ficha pedem confirmação', async ({ page }) => {
    await simularParametros(page, gravados())
    await preencher(page)
    for (const link of ['Parâmetros', 'Beta']) {
      await page.getByRole('link', { name: link, exact: true }).click()
      await botao(page, 'Continuar preenchendo').click()
      await expect(page).toHaveURL('/estoque-parado')
      await expect(observacao(page)).toHaveValue('rascunho')
    }
    await page.getByRole('link', { name: 'Parâmetros', exact: true }).click()
    await botao(page, 'Descartar').click()
    await expect(page).toHaveURL('/parametros')
  })

  test('menu "Estoque parado" a partir da outra aba pede confirmação', async ({ page }) => {
    await abrir(page, [item({ decisao: 'decidido' })])
    await aba(page, 'Decididos').click()
    await botao(page, 'Alterar: Produto fictício').click()
    await observacao(page).fill('mudei')
    await page.getByRole('link', { name: 'Estoque parado', exact: true }).click()
    await botao(page, 'Continuar preenchendo').click()
    await expect(page).toHaveURL('/estoque-parado?aba=decididos')
    await expect(observacao(page)).toHaveValue('mudei')
  })

  test('"Cancelar" fecha sem perguntar e devolve o foco; sem mudança, nada pergunta', async ({
    page,
  }) => {
    await preencher(page)
    await botao(page, 'Cancelar').click()
    await expect(decidirEm(page, 'Alfa')).toBeFocused()
    await decidirEm(page, 'Alfa').click()
    await decidirEm(page, 'Beta').click()
    await aba(page, 'Decididos').click()
    await expect(dialogo(page)).toHaveCount(0)
  })
})

test('não avaliados: recolhidos, com motivo', async ({ page }) => {
  const base = { categoria: 'C', fornecedor: 'F01', classe: 'C' as const, item_novo: false }
  await simularParado(page, [item()], (e) => {
    e.nao_avaliados = [
      { ...base, sku: 'N1', descricao: 'Sem venda', motivo: 'sem_demanda_conhecida', estoque_atual: 3, capital: 30 },
      { ...base, sku: 'N2', descricao: 'Parado não', motivo: 'demanda_zero', estoque_atual: 1, capital: 10 },
    ]
  })
  await page.goto('/estoque-parado')
  const linhas = page.locator('details li')
  await expect(page.getByText('2 produtos sem dados para avaliar')).toBeVisible()
  await expect(linhas.first()).toBeHidden()
  await page.getByText('2 produtos sem dados para avaliar').click()
  await expect(page.locator('details')).toContainText('Não contam como parados.')
  await expect(linhas).toHaveText([
    /Sem venda \(N1\): estoque de 3 un, capital de R\$\s30,00\.\s*Sem demanda conhecida\./,
    /Demanda zero\./,
  ])
})

test('nada parado: frase e abas vazias', async ({ page }) => {
  await abrir(page, [])
  await expect(page.getByRole('main')).toContainText('Nada parado no momento.')
  await expect(page.getByRole('tabpanel')).toContainText('Nada para decidir.')
  await aba(page, 'Decididos').click()
  await expect(page.getByRole('tabpanel')).toContainText('Nenhum produto decidido ainda.')
  await expect(page.locator('details')).toHaveCount(0)
})

test('mais de 50: "Mostrar mais", e a ficha volta para o mesmo lugar', async ({ page }) => {
  const muitos = Array.from({ length: 120 }, (_, i) =>
    item({
      sku: `S${String(i).padStart(3, '0')}`,
      descricao: `Item ${i}`,
      decisao: 'decidido',
      capital: 1000 - i,
    }),
  )
  await simularFicha(page, ficha((d) => (d.cadastro.sku = 'S070')))
  await abrir(page, muitos)
  await aba(page, 'Decididos').click()
  await expect(itens(page)).toHaveCount(50)
  await botao(page, 'Mostrar mais').click()
  await expect(itens(page)).toHaveCount(100)
  await expect(nomes(page).nth(50)).toBeFocused()

  await page.getByRole('link', { name: 'Item 70', exact: true }).click()
  await expect(page.getByRole('link', { name: 'Estoque parado', exact: true })).toHaveAttribute(
    'aria-current',
    'true',
  )
  await page.reload()
  await page.getByRole('link', { name: 'Voltar para Estoque parado' }).click()
  await expect(page).toHaveURL('/estoque-parado?aba=decididos&decididos=100')
  await expect(itens(page)).toHaveCount(100)
})

for (const [codigo, destino, situacao] of [
  ['dados_nao_carregados', '/arquivos', vazia],
  ['parametros_ausentes', '/parametros', comDados],
] as const) {
  test(`409 ${codigo}: leva para ${destino}`, async ({ page }) => {
    await simularParametros(page)
    await page.route(ROTA_PARADO, async (rota) => {
      await simularSituacao(page, situacao)
      await rota.fulfill({ status: 409, json: erroApi(codigo) })
    })
    await page.goto('/estoque-parado')
    await expect(page).toHaveURL(destino)
  })
}

test('409 parametros_fora_dos_limites: fica e oferece corrigir', async ({ page }) => {
  await page.route(ROTA_PARADO, (rota) =>
    rota.fulfill({ status: 409, json: erroApi('parametros_fora_dos_limites') }),
  )
  await page.goto('/estoque-parado')
  await expect(page.getByRole('link', { name: 'Corrigir parâmetros' })).toBeVisible()
})

for (const { nome, status, mensagem } of [
  { nome: '500', status: 500, mensagem: 'Mensagem da API (erro_interno).' },
  { nome: 'API desligada', status: 0, mensagem: 'Não foi possível falar com o servidor.' },
]) {
  test(`${nome} ao abrir: mensagem e "Tentar de novo"`, async ({ page }) => {
    let ligada = false
    await page.route(ROTA_PARADO, (rota) => {
      if (ligada) return rota.fulfill({ json: parado() })
      return status ? rota.fulfill({ status, json: erroApi('erro_interno') }) : rota.abort()
    })
    await page.goto('/estoque-parado')
    await expect(page.getByRole('alert')).toContainText(mensagem)
    ligada = true
    await botao(page, 'Tentar de novo').click()
    await expect(page.getByRole('tablist')).toBeVisible()
  })
}

test('carregando', async ({ page }) => {
  await page.route(ROTA_PARADO, () => {})
  await page.goto('/estoque-parado')
  await expect(page.getByText('Calculando...')).toBeVisible()
  await expect(page.getByRole('tablist')).toHaveCount(0)
})

test('tudo pelo teclado', async ({ page }) => {
  const api = await abrir(page)
  await irAte(page, decidirEm(page))
  await page.keyboard.press('Enter')
  await expect(opcao(page, 'Pendente')).toBeFocused()
  await page.keyboard.press('ArrowDown')
  await expect(opcao(page, 'Em análise')).toBeChecked()
  await irAte(page, observacao(page))
  await page.keyboard.type('pelo teclado')
  await irAte(page, salvar(page))
  await page.keyboard.press('Enter')
  await expect(decidirEm(page)).toBeFocused()
  expect(api.enviados[0]!.corpo).toEqual({ status: 'em_analise', observacao: 'pelo teclado' })
})

test('no computador, os quatro dados numa linha e o botão no canto de cima', async ({ page }) => {
  await abrir(page)
  const topos = await itens(page)
    .locator('dl > div')
    .evaluateAll((es) => es.map((e) => Math.round(e.getBoundingClientRect().top)))
  expect(topos).toHaveLength(4)
  expect(new Set(topos).size).toBe(1)
  const botaoY = (await decidirEm(page).boundingBox())!.y
  expect(botaoY).toBeLessThan(topos[0]!)
})

test.describe('tela de 360px', () => {
  test.use({ viewport: { width: 360, height: 720 } })

  test('"Decidir" fica no fim do bloco, depois do produto no teclado', async ({ page }) => {
    await abrir(page, [item({ observacao_decisao: 'anotado' })])
    const fim = (await itens(page).locator('.observacao').boundingBox())!
    expect((await decidirEm(page).boundingBox())!.y).toBeGreaterThan(fim.y + fim.height - 1)
    await itens(page).getByRole('link').focus()
    await page.keyboard.press('Tab')
    await expect(decidirEm(page)).toBeFocused()
  })

  test('blocos sem rolar para o lado, com a decisão aberta', async ({ page }) => {
    await abrir(page, [
      item({
        sku: 'S'.repeat(64),
        descricao: 'D'.repeat(120),
        capital: 9_999_999_999.99,
        estoque_atual: 2147483647,
        observacao_decisao: 'o'.repeat(2000),
        abaixo_do_custo: true,
        item_novo: true,
      }),
    ])
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
    await page.getByRole('button', { name: /^Decidir/ }).click()
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
  })
})
