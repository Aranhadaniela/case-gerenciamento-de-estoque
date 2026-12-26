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
import {
  adicionarCampanha,
  campanha,
  campo,
  confirmacaoDeSaida,
  conferir,
  preencher,
  PREENCHIDO,
  salvar,
} from '../apoio/parametros'
import { irAte, sobraLateral } from '../apoio/tela'
import type { CampoInvalido, ParametrosResposta } from '../../src/tipos/api'
import type { Route } from '@playwright/test'

test.beforeEach(async ({ page }) => {
  await simularSituacao(page, vazia)
})

const salvos = 'Parâmetros salvos.'

test('sem nada gravado, os campos começam vazios e todos são obrigatórios', async ({ page }) => {
  const enviados = await simularParametros(page)
  await page.goto('/parametros')
  for (const rotulo of Object.keys(PREENCHIDO)) await expect(campo(page, rotulo)).toHaveValue('')

  await salvar(page).click()
  for (const rotulo of Object.keys(PREENCHIDO)) {
    await expect(campo(page, rotulo)).toHaveAccessibleDescription(/Preencha este campo/)
  }
  await expect(campo(page, 'Orçamento de 90 dias')).toBeFocused()
  expect(enviados).toEqual([])
})

test('o erro aparece ao sair do campo, não enquanto digita', async ({ page }) => {
  await simularParametros(page)
  await page.goto('/parametros')
  const orcamento = campo(page, 'Orçamento de 90 dias')
  await orcamento.pressSequentially('1.5')
  await expect(orcamento).not.toHaveAttribute('aria-invalid')
  await orcamento.blur()
  await expect(orcamento).toHaveAccessibleDescription(/Use vírgula/)
  await orcamento.pressSequentially('0')
  await expect(orcamento).not.toHaveAttribute('aria-invalid')
})

test('números brasileiros, com e sem ponto de milhar', async ({ page }) => {
  const enviados = await simularParametros(page)
  await page.goto('/parametros')
  await preencher(page, { 'Orçamento de 90 dias': '1.234,56', 'Custo de capital': '12,5' })
  await salvar(page).click()
  await expect(page.getByText(salvos)).toBeVisible()

  await campo(page, 'Orçamento de 90 dias').fill('1234567,8')
  await salvar(page).click()
  await expect(campo(page, 'Orçamento de 90 dias')).toHaveValue('1.234.567,80')

  expect(enviados.map((p) => p.orcamento_90_dias)).toEqual([1234.56, 1234567.8])
  expect(enviados[0]!.custo_capital_ano).toBe(0.125)
})

test('1.5 é recusado, sem adivinhar', async ({ page }) => {
  const enviados = await simularParametros(page)
  await page.goto('/parametros')
  await preencher(page, { 'Custo de capital': '1.5' })
  await salvar(page).click()
  await expect(campo(page, 'Custo de capital')).toHaveAccessibleDescription(/Use vírgula/)
  await expect(campo(page, 'Custo de capital')).toBeFocused()
  expect(enviados).toEqual([])
})

test('campo vazio não vira zero, e zero digitado é enviado', async ({ page }) => {
  const enviados = await simularParametros(page)
  await page.goto('/parametros')
  await preencher(page, { 'Desconto máximo': '' })
  await salvar(page).click()
  await expect(campo(page, 'Desconto máximo')).toBeFocused()
  expect(enviados).toEqual([])

  await campo(page, 'Desconto máximo').fill('0')
  await salvar(page).click()
  await expect(page.getByText(salvos)).toBeVisible()
  expect(enviados.map((p) => p.desconto_maximo)).toEqual([0])
})

const foraDoLimite = [
  ['Orçamento de 90 dias', '0', /maior que zero/],
  ['Orçamento de 90 dias', '10.000.000.000', /grande demais/],
  ['Custo de capital', '100,01', /de 0 a 100/],
  ['Armazenagem', '-1', /de 0 a 100/],
  ['Desconto máximo', '12,345', /duas casas/],
  ['Classe A', '49,9', /de 50 a 99,9/],
  ['Classe C', '100', /de 50 a 99,9/],
  ['Limite de cobertura', '0', /maior que zero/],
  ['Período de revisão', '7,5', /inteiro/],
  ['Período de revisão', 'dez', /Digite um número/],
  ['Período de revisão', '3651', /Use no máximo 3650 dias/],
  ['Limite de cobertura', '3651', /Use no máximo 3650 dias/],
] as const

test('limites do backend', async ({ page }) => {
  await simularParametros(page)
  await page.goto('/parametros')
  for (const [rotulo, texto, mensagem] of foraDoLimite) {
    await campo(page, rotulo).fill(texto)
    await campo(page, rotulo).blur()
    await expect(campo(page, rotulo), `${rotulo} = ${texto}`).toHaveAccessibleDescription(mensagem)
  }
})

test('campanha: campos obrigatórios e fim depois do início', async ({ page }) => {
  const enviados = await simularParametros(page)
  await page.goto('/parametros')
  await preencher(page)
  await page.getByRole('button', { name: 'Adicionar campanha' }).click()
  await expect(campanha(page, 1).getByLabel('Nome')).toBeFocused()

  await salvar(page).click()
  await expect(campanha(page, 1).getByLabel('Nome')).toHaveAccessibleDescription(/o nome/)
  await expect(campanha(page, 1).getByLabel('Início')).toHaveAccessibleDescription(/de início/)
  await expect(campanha(page, 1).getByLabel('Fim')).toHaveAccessibleDescription(/de fim/)

  await campanha(page, 1).getByLabel('Nome').fill('Teste')
  await campanha(page, 1).getByLabel('Início').fill('2026-11-20')
  for (const fim of ['2026-11-19', '2026-11-20']) {
    await campanha(page, 1).getByLabel('Fim').fill(fim)
    await salvar(page).click()
    await expect(campanha(page, 1).getByLabel('Fim')).toHaveAccessibleDescription(
      /depois do início/,
    )
  }
  expect(enviados).toEqual([])
})

const FORA_DO_PERIODO = /Use uma data entre 01\/01\/2000 e 31\/12\/2100/
const muitas = (quantas: number) =>
  Array.from({ length: quantas }, (_, i) => ({
    nome: `C${i + 1}`,
    inicio: '2026-11-20',
    fim: '2026-11-30',
  }))

test('os valores máximos são aceitos', async ({ page }) => {
  const enviados = await simularParametros(page)
  await page.goto('/parametros')
  await preencher(page, { 'Limite de cobertura': '3650', 'Período de revisão': '3.650' })
  await adicionarCampanha(page, 1, 'x'.repeat(200), '2000-01-01', '2100-12-31')
  await salvar(page).click()
  await expect(page.getByText(salvos)).toBeVisible()
  expect(enviados[0]).toMatchObject({
    limite_cobertura_dias: 3650,
    periodo_revisao_dias: 3650,
    campanhas: [{ nome: 'x'.repeat(200), inicio: '2000-01-01', fim: '2100-12-31' }],
  })
})

test('datas e nome de campanha fora do limite não são enviados', async ({ page }) => {
  const enviados = await simularParametros(page, gravados())
  await page.goto('/parametros')
  await adicionarCampanha(page, 1, 'x'.repeat(201), '1999-12-31', '2101-01-01')
  await salvar(page).click()

  const c = campanha(page, 1)
  await expect(c.getByLabel('Nome')).toHaveAccessibleDescription(/no máximo 200 caracteres/)
  await expect(c.getByLabel('Início')).toHaveAccessibleDescription(FORA_DO_PERIODO)
  await expect(c.getByLabel('Fim')).toHaveAccessibleDescription(FORA_DO_PERIODO)
  expect(enviados).toEqual([])
})

test('com 50 campanhas não dá para adicionar outra', async ({ page }) => {
  await simularParametros(page, gravados({ campanhas: muitas(49) }))
  await page.goto('/parametros')
  const adicionar = page.getByRole('button', { name: 'Adicionar campanha' })
  await adicionar.click()
  await expect(adicionar).toBeDisabled()
  await expect(page.getByText('Limite de 50 campanhas.')).toBeVisible()

  await page.getByRole('button', { name: 'Remover campanha 50', exact: true }).click()
  await expect(adicionar).toBeEnabled()
  await expect(adicionar).toBeFocused()
})

test.describe('valor gravado antes dos limites', () => {
  test('abre com os erros à mostra e pode ser corrigido', async ({ page }) => {
    const enviados = await simularParametros(
      page,
      gravados({
        limite_cobertura_dias: 2147483647,
        periodo_revisao_dias: 100000,
        campanhas: [{ nome: 'y'.repeat(300), inicio: '0001-01-01', fim: '9999-12-31' }],
      }),
    )
    await page.goto('/parametros')
    const c = campanha(page, 1)
    await expect(campo(page, 'Limite de cobertura')).toHaveValue('2.147.483.647')
    await expect(campo(page, 'Período de revisão')).toHaveValue('100.000')
    await expect(c.getByLabel('Início')).toHaveValue('0001-01-01')
    await expect(c.getByLabel('Fim')).toHaveValue('9999-12-31')
    for (const rotulo of ['Limite de cobertura', 'Período de revisão']) {
      await expect(campo(page, rotulo)).toHaveAccessibleDescription(/Use no máximo 3650 dias/)
    }
    await expect(c.getByLabel('Nome')).toHaveAccessibleDescription(/200 caracteres/)
    await expect(c.getByLabel('Início')).toHaveAccessibleDescription(FORA_DO_PERIODO)
    await expect(c.getByLabel('Fim')).toHaveAccessibleDescription(FORA_DO_PERIODO)

    await salvar(page).click()
    await expect(campo(page, 'Limite de cobertura')).toBeFocused()
    expect(enviados).toEqual([])

    await campo(page, 'Limite de cobertura').fill('120')
    await campo(page, 'Período de revisão').fill('14')
    await c.getByLabel('Nome').fill('Corrigida')
    await c.getByLabel('Início').fill('2026-11-20')
    await c.getByLabel('Fim').fill('2026-11-30')
    await salvar(page).click()
    await expect(page.getByText(salvos)).toBeVisible()
    expect(enviados).toEqual([
      { ...parametros, campanhas: [{ nome: 'Corrigida', inicio: '2026-11-20', fim: '2026-11-30' }] },
    ])
  })

  test('mais de 50 campanhas: avisa quantas remover', async ({ page }) => {
    const enviados = await simularParametros(page, gravados({ campanhas: muitas(52) }))
    await page.goto('/parametros')
    const aviso = page.getByText('Há 52 campanhas e o máximo é 50. Remova 2 para salvar.')
    await expect(aviso).toBeVisible()
    await salvar(page).click()
    expect(enviados).toEqual([])

    await page.getByRole('button', { name: 'Remover campanha 52', exact: true }).click()
    await page.getByRole('button', { name: 'Remover campanha 51', exact: true }).click()
    await expect(page.getByText('Há 50 campanhas')).toBeHidden()
    await expect(page.getByText('Limite de 50 campanhas.')).toBeFocused()
    await salvar(page).click()
    await expect(page.getByText(salvos)).toBeVisible()
    expect(enviados[0]!.campanhas).toHaveLength(50)
  })
})

test('422 aparece no campo certo, inclusive em uma campanha', async ({ page }) => {
  const detalhes: CampoInvalido[] = [
    { campo: 'nivel_servico.B', motivo: 'Input should be less than or equal to 0.999' },
    { campo: 'campanhas.1', motivo: 'Value error, o início da campanha deve ser antes do fim' },
    { campo: 'campo_novo', motivo: 'Field required' },
  ]
  await simularParametros(page, gravados(), (r) =>
    r.fulfill({ status: 422, json: erroApi('entrada_invalida', detalhes) }),
  )
  await page.goto('/parametros')
  await adicionarCampanha(page, 1, 'Primeira', '2026-08-01', '2026-08-05')
  await adicionarCampanha(page, 2, 'Segunda', '2026-11-20', '2026-11-30')
  await salvar(page).click()

  await expect(campo(page, 'Classe B')).toHaveAccessibleDescription(/servidor não aceitou/)
  await expect(campo(page, 'Classe B')).toBeFocused()
  await expect(campanha(page, 2).getByLabel('Fim')).toHaveAccessibleDescription(
    /antes do fim/,
  )
  await expect(campanha(page, 1).getByLabel('Fim')).not.toHaveAttribute('aria-invalid')
  await expect(page.getByRole('alert')).toContainText('campo_novo')

  // Remover a primeira não muda o erro de campanha.
  await page.getByRole('button', { name: 'Remover campanha 1' }).click()
  await expect(campanha(page, 1).getByLabel('Fim')).toHaveAccessibleDescription(/antes do fim/)
})

const falhas: { nome: string; falhar: (r: Route) => Promise<void>; mensagem: string }[] = [
  {
    nome: '403',
    falhar: (r) => r.fulfill({ status: 403, json: erroApi('origem_nao_permitida') }),
    mensagem: 'O endereço usado não é aceito.',
  },
  // Hoje o PUT não devolve 409 nem 503: se passar a devolver, a mensagem da API aparece.
  {
    nome: '409',
    falhar: (r) => r.fulfill({ status: 409, json: erroApi('conflito') }),
    mensagem: 'Mensagem da API (conflito).',
  },
  {
    nome: '503',
    falhar: (r) => r.fulfill({ status: 503, json: erroApi('indisponivel') }),
    mensagem: 'Mensagem da API (indisponivel).',
  },
  {
    nome: '500',
    falhar: (r) => r.fulfill({ status: 500, json: erroApi('erro_interno') }),
    mensagem: 'Mensagem da API (erro_interno).',
  },
  {
    nome: 'API desligada',
    falhar: (r) => r.abort('connectionrefused'),
    mensagem: 'Não foi possível falar com o servidor.',
  },
]

for (const { nome, falhar, mensagem } of falhas) {
  test(`${nome} ao salvar: mantém o que foi digitado e permite tentar de novo`, async ({
    page,
  }) => {
    let primeira = true
    await simularParametros(page, gravados(), (r) => {
      if (!primeira) return r.fulfill({ json: gravados({ periodo_revisao_dias: 21 }) })
      primeira = false
      return falhar(r)
    })
    await page.goto('/parametros')
    await campo(page, 'Período de revisão').fill('21')
    await salvar(page).click()

    await expect(page.getByRole('alert')).toContainText(mensagem)
    await conferir(page, { 'Período de revisão': '21' })
    await expect(page.getByText(salvos)).toBeHidden()

    await salvar(page).click()
    await expect(page.getByText(salvos)).toBeVisible()
  })
}

test('carregando e falha ao consultar: sem formulário e sem salvar por cima', async ({ page }) => {
  let liberar = () => {}
  const espera = new Promise<void>((ok) => (liberar = ok))
  let ligada = false
  await page.route(
    (url) => url.pathname === '/api/parametros',
    async (r) => {
      if (ligada) return r.fulfill({ json: gravados() })
      await espera
      return r.fulfill({ status: 500, json: erroApi('erro_interno') })
    },
  )
  await page.goto('/parametros')
  await expect(page.getByText('Carregando...')).toBeVisible()
  await expect(page.getByRole('textbox')).toHaveCount(0)
  liberar()

  await expect(page.getByRole('alert')).toContainText('Mensagem da API (erro_interno).')
  await expect(page.getByRole('textbox')).toHaveCount(0)
  await expect(salvar(page)).toHaveCount(0)

  ligada = true
  await page.getByRole('button', { name: 'Tentar de novo' }).click()
  await conferir(page)
})

test('dois cliques em salvar geram uma só chamada', async ({ page }) => {
  let responder = () => {}
  const podeResponder = new Promise<void>((ok) => (responder = ok))
  const enviados = await simularParametros(page, gravados(), async (r) => {
    await podeResponder
    await r.fulfill({ json: gravados() })
  })
  await page.goto('/parametros')
  await salvar(page).dblclick()
  await expect(page.getByRole('button', { name: 'Salvando...' })).toBeDisabled()
  responder()
  await expect(page.getByText(salvos)).toBeVisible()
  expect(enviados).toHaveLength(1)
})

test('próximo passo sem dados: enviar arquivos', async ({ page }) => {
  await simularParametros(page, gravados())
  await page.goto('/parametros')
  await salvar(page).click()
  await expect(page.getByRole('link', { name: 'Enviar arquivos' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Ver a visão geral' })).toBeHidden()
})

test('próximo passo com dados: visão geral, com o menu liberado', async ({ page }) => {
  await simularSituacao(page, comDados)
  await simularParametros(page)
  await page.goto('/parametros')
  await expect(page.getByRole('link', { name: 'Compras', exact: true })).toBeDisabled()
  await preencher(page)
  await simularSituacao(page, { ...comDados, tem_parametros: true })
  await salvar(page).click()
  await expect(page.getByRole('link', { name: 'Ver a visão geral' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Compras', exact: true })).toBeEnabled()
})

test.describe('mudanças não salvas', () => {
  test('cancelar fica na tela, confirmar sai', async ({ page }) => {
    await simularParametros(page, gravados())
    await page.goto('/parametros')
    await expect(page.getByText('Há mudanças não salvas.')).toBeHidden()
    await campo(page, 'Classe A').fill('97')
    await expect(page.getByText('Há mudanças não salvas.')).toBeVisible()

    const arquivos = page.getByRole('link', { name: 'Arquivos', exact: true })
    await arquivos.click()
    await expect(confirmacaoDeSaida(page)).toBeVisible()
    await page.getByRole('button', { name: 'Continuar na tela' }).click()
    await expect(page).toHaveURL('/parametros')
    await expect(page).toHaveTitle('Parâmetros · Decisão de estoque')
    await expect(campo(page, 'Classe A')).toHaveValue('97')
    await expect(arquivos).toBeFocused()

    await arquivos.click()
    await page.getByRole('button', { name: 'Sair sem salvar' }).click()
    await expect(page).toHaveURL('/arquivos')
  })

  test('o botão Voltar do navegador também pergunta', async ({ page }) => {
    await simularParametros(page, gravados())
    await page.goto('/arquivos')
    await page.getByRole('link', { name: 'Parâmetros' }).click()
    await campo(page, 'Classe A').fill('97')
    await page.goBack()
    await expect(confirmacaoDeSaida(page)).toBeVisible()
    await page.getByRole('button', { name: 'Continuar na tela' }).click()
    await expect(page).toHaveURL('/parametros')
  })

  test('ao fechar a aba, o navegador avisa', async ({ page }) => {
    await simularParametros(page, gravados())
    await page.goto('/parametros')
    await campo(page, 'Classe A').fill('97')
    const aviso = page.waitForEvent('dialog')
    await page.close({ runBeforeUnload: true })
    const dialogo = await aviso
    expect(dialogo.type()).toBe('beforeunload')
    await dialogo.dismiss()
  })

  test('sem mudança, ou depois de salvar, sai direto', async ({ page }) => {
    await simularParametros(page, gravados())
    await page.goto('/parametros')
    await campo(page, 'Classe A').fill('97')
    await salvar(page).click()
    await expect(page.getByText(salvos)).toBeVisible()
    await page.getByRole('link', { name: 'Arquivos', exact: true }).click()
    await expect(page).toHaveURL('/arquivos')
  })
})

test.describe('no fuso America/Sao_Paulo', () => {
  test.use({ timezoneId: 'America/Sao_Paulo' })

  test('as datas não mudam de dia', async ({ page }) => {
    const guardado: ParametrosResposta = gravados({
      campanhas: [{ nome: 'Virada', inicio: '2026-01-01', fim: '2026-12-31' }],
    })
    const enviados = await simularParametros(page, guardado)
    await page.goto('/parametros')
    expect(await page.evaluate(() => Intl.DateTimeFormat().resolvedOptions().timeZone)).toBe(
      'America/Sao_Paulo',
    )
    await expect(campanha(page, 1).getByLabel('Início')).toHaveValue('2026-01-01')
    await expect(campanha(page, 1).getByLabel('Fim')).toHaveValue('2026-12-31')

    await adicionarCampanha(page, 2, 'Nova', '2026-03-01', '2026-03-02')
    await salvar(page).click()
    await expect(page.getByText(salvos)).toBeVisible()
    expect(enviados[0]!.campanhas).toEqual([
      { nome: 'Virada', inicio: '2026-01-01', fim: '2026-12-31' },
      { nome: 'Nova', inicio: '2026-03-01', fim: '2026-03-02' },
    ])
    await expect(campanha(page, 2).getByLabel('Início')).toHaveValue('2026-03-01')
  })
})

test('preencher e salvar só com o teclado', async ({ page }) => {
  const enviados = await simularParametros(page)
  await page.goto('/parametros')
  await expect(campo(page, 'Orçamento de 90 dias')).toBeVisible()

  for (const [rotulo, texto] of Object.entries(PREENCHIDO)) {
    await irAte(page, campo(page, rotulo))
    await page.keyboard.type(texto)
  }
  await irAte(page, page.getByRole('button', { name: 'Adicionar campanha' }))
  await page.keyboard.press('Enter')
  await expect(campanha(page, 1).getByLabel('Nome')).toBeFocused()
  await page.keyboard.type('Teste')
  // O campo de data tem três partes, na ordem do idioma pt-BR: dia, mês e ano.
  await page.keyboard.press('Tab')
  await page.keyboard.type('20112026')
  await irAte(page, campanha(page, 1).getByLabel('Fim'))
  await page.keyboard.type('30112026')

  await irAte(page, salvar(page))
  await page.keyboard.press('Space')
  await expect(page.getByText(salvos)).toBeVisible()
  expect(enviados).toEqual([
    { ...parametros, campanhas: [{ nome: 'Teste', inicio: '2026-11-20', fim: '2026-11-30' }] },
  ])
})

test.describe('tela de 360px', () => {
  test.use({ viewport: { width: 360, height: 720 } })

  test('não rola para o lado, vazia, com erros, preenchida e na confirmação', async ({ page }) => {
    await simularParametros(page)
    await page.goto('/parametros')
    await salvar(page).click()
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)

    await preencher(page)
    await adicionarCampanha(page, 1, 'Nome bem comprido de campanha', '2026-11-20', '2026-11-30')
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)

    await page.getByRole('button', { name: 'Menu', exact: true }).click()
    await page.getByRole('link', { name: 'Arquivos', exact: true }).click()
    await expect(confirmacaoDeSaida(page)).toBeInViewport()
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
  })
})

test('"R$" vem antes do campo; as outras unidades, depois', async ({ page }) => {
  await simularParametros(page, gravados())
  await page.goto('/parametros')
  const posicao = (nome: string) =>
    campo(page, nome).evaluate((entrada) => ({
      antes: entrada.previousElementSibling?.textContent ?? null,
      depois: entrada.nextElementSibling?.textContent ?? null,
    }))
  await expect(campo(page, 'Orçamento de 90 dias')).toBeVisible()
  expect(await posicao('Orçamento de 90 dias')).toEqual({ antes: 'R$', depois: null })
  expect(await posicao('Custo de capital')).toEqual({ antes: null, depois: '% ao ano' })
  await expect(campo(page, 'Orçamento de 90 dias')).toHaveAccessibleDescription(/^R\$ Quanto dá para gastar/)
})
