import {
  itemDoRascunho,
  rascunho,
  rodada,
  ROTA_MENSAGEM,
  ROTA_RASCUNHO,
  ROTA_RODAR,
  ROTA_ULTIMA,
  simularUltima,
} from '../apoio/agente'
import { comDados, erroApi, expect, simularSituacao, test, vazia } from '../apoio/simular'
import { ficha, simularFicha } from '../apoio/sku'
import { irAte, sobraLateral } from '../apoio/tela'
import type { Page, Route } from '@playwright/test'
import type { RodadaDoAgente, Situacao } from '../../src/tipos/api'

const comAgente: Situacao = {
  ...comDados,
  tem_parametros: true,
  agente: { configurado: true, liberado: true },
}

test.beforeEach(async ({ page }) => {
  await simularSituacao(page, comAgente)
})

const tela = (page: Page) => page.getByRole('main')
const botao = (page: Page, nome: string) => page.getByRole('button', { name: nome, exact: true })
const preparar = (page: Page) => botao(page, 'Preparar pedidos')
const enviar = (page: Page) => botao(page, 'Enviar e preparar')
const caixa = (page: Page) => page.getByRole('checkbox')
const pedidos = (page: Page) => page.getByRole('article')
const alerta = (page: Page) => page.getByRole('alert')

async function abrir(page: Page, r: RodadaDoAgente | null = rodada()) {
  await simularUltima(page, () => r)
  await page.goto('/preparar-pedidos')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Preparar pedidos')
  await expect(page.getByText('Calculando...')).toBeHidden()
}

async function confirmarEnvio(page: Page) {
  await preparar(page).click()
  await caixa(page).check()
  await enviar(page).click()
}

/** POST que responde quando o teste mandar. Devolve os corpos enviados. */
async function simularRodar(page: Page, responder: (rota: Route) => Promise<unknown>) {
  const corpos: unknown[] = []
  await page.route(ROTA_RODAR, async (rota) => {
    corpos.push(rota.request().postDataJSON())
    await responder(rota)
  })
  return corpos
}

const porta = () => {
  let abrirPorta = () => {}
  const espera = new Promise<void>((ok) => (abrirPorta = ok))
  return { espera, abrir: () => abrirPorta() }
}

test('nunca rodou: o início, sem resultado', async ({ page }) => {
  await abrir(page, null)
  await expect(tela(page)).toContainText('Nada é enviado a fornecedores')
  await expect(tela(page)).toContainText('as contas são do app, não da IA')
  await expect(preparar(page)).toBeVisible()
  await expect(pedidos(page)).toHaveCount(0)
  await expect(tela(page)).not.toContainText('Resultado')
})

for (const [nome, agente, texto] of [
  ['não configurado', { configurado: false, liberado: true }, 'nenhum serviço de IA foi configurado'],
  ['não liberado', { configurado: true, liberado: false }, 'o envio de dados à IA não foi liberado'],
] as const) {
  test(`agente ${nome}: explica, sem botão de rodar; a rodada anterior aparece`, async ({ page }) => {
    await simularSituacao(page, { ...comAgente, agente })
    await abrir(page)
    await expect(tela(page)).toContainText(texto)
    await expect(page.getByRole('link', { name: 'Ver as compras' })).toBeVisible()
    await expect(preparar(page)).toHaveCount(0)
    await expect(botao(page, 'Tentar de novo')).toHaveCount(0)
    await expect(pedidos(page)).toHaveCount(1)
  })
}

test('confirmação: o que vai e o que não vai; só envia com a caixa marcada', async ({ page }) => {
  // Sem simular o POST: um envio faria o teste falhar.
  await abrir(page, null)
  await preparar(page).click()
  await expect(page.getByRole('heading', { name: 'Antes de enviar' })).toBeFocused()
  await expect(tela(page)).toContainText(/Vão para o serviço de IA:.*códigos de produto e de fornecedor/)
  await expect(tela(page)).toContainText(/Não vão:.*marcas, descrições.*nomes de fornecedores/)
  await expect(tela(page)).not.toContainText('Há rascunhos para revisar')
  await expect(caixa(page)).not.toBeChecked()
  await expect(enviar(page)).toBeDisabled()
  await caixa(page).check()
  await expect(enviar(page)).toBeEnabled()
  await botao(page, 'Cancelar').click()
  await expect(preparar(page)).toBeFocused()
  // Não fica guardada.
  await preparar(page).click()
  await expect(caixa(page)).not.toBeChecked()
})

test('com pendentes, avisa o que a nova preparação faz', async ({ page }) => {
  await abrir(page)
  await preparar(page).click()
  await expect(tela(page)).toContainText('substitui os pendentes e mantém os aprovados')
  await expect(tela(page)).not.toContainText('copie')
})

test('resposta lenta e clique duplo: uma chamada, progresso e resultado anunciados', async ({
  page,
}) => {
  const { espera, abrir: liberar } = porta()
  const corpos = await simularRodar(page, async (rota) => {
    await espera
    await rota.fulfill({ json: rodada() })
  })
  await abrir(page, null)
  await preparar(page).click()
  await caixa(page).check()
  await enviar(page).dblclick()
  await expect(page.getByRole('status').filter({ hasText: 'Preparando os pedidos...' })).toContainText(
    'Pode levar alguns minutos.',
  )
  await expect(enviar(page)).toBeDisabled()
  await expect(tela(page)).not.toContainText('%')
  liberar()
  await expect(page.getByRole('status').filter({ hasText: 'Pedidos preparados.' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Resultado' })).toBeFocused()
  await expect(pedidos(page)).toHaveCount(1)
  expect(corpos).toEqual([{ confirmo_envio_ia: true }])
})

test('sair durante a preparação avisa; ao voltar, continua e mostra o resultado', async ({ page }) => {
  const { espera, abrir: liberar } = porta()
  let feita: RodadaDoAgente | null = null
  await simularRodar(page, async (rota) => {
    await espera
    feita = rodada()
    await rota.fulfill({ json: feita })
  })
  await simularUltima(page, () => feita)
  await page.goto('/preparar-pedidos')
  await confirmarEnvio(page)

  await page.getByRole('link', { name: 'Arquivos', exact: true }).click()
  const dialogo = page.getByRole('alertdialog')
  await expect(dialogo).toContainText('pode continuar no servidor')
  await botao(page, 'Continuar na tela').click()
  await expect(page).toHaveURL('/preparar-pedidos')

  await page.route(
    (url) => url.pathname === '/api/parametros',
    (rota) => rota.fulfill({ json: { definidos: false } }),
  )
  await page.getByRole('link', { name: 'Parâmetros', exact: true }).click()
  await botao(page, 'Sair da tela').click()
  await expect(page).toHaveURL('/parametros')
  await page.getByRole('link', { name: 'Preparar pedidos', exact: true }).click()
  await expect(tela(page)).toContainText('Preparando os pedidos...')
  await expect(preparar(page)).toBeDisabled()
  liberar()
  await expect(pedidos(page)).toHaveCount(1)
})

for (const { nome, resposta } of [
  { nome: 'a conexão cai', resposta: (r: Route) => r.abort() },
  { nome: 'o proxy responde sem corpo', resposta: (r: Route) => r.fulfill({ status: 504, body: '' }) },
]) {
  test(`${nome} e a rodada terminou: mostra o resultado`, async ({ page }) => {
    let atual = rodada({ id: 6, resumo: 'Resumo antigo.' })
    await simularRodar(page, async (rota) => {
      atual = rodada({ id: 7, resumo: 'Resumo novo.' })
      await resposta(rota)
    })
    await simularUltima(page, () => atual)
    await page.goto('/preparar-pedidos')
    await confirmarEnvio(page)
    await expect(tela(page)).toContainText('Resumo novo.')
    await expect(alerta(page)).toHaveCount(0)
  })
}

test('a conexão cai e não terminou: confere antes de oferecer nova tentativa', async ({ page }) => {
  let atual = rodada({ id: 6 })
  await simularRodar(page, (rota) => rota.abort())
  const consultas = await simularUltima(page, () => atual)
  await page.goto('/preparar-pedidos')
  await confirmarEnvio(page)
  await expect(alerta(page)).toContainText('ainda não há resultado novo')
  expect(consultas).toHaveLength(2)
  await expect(botao(page, 'Tentar de novo')).toBeVisible()
  await expect(pedidos(page)).toHaveCount(1)
  atual = rodada({ id: 8, resumo: 'Chegou depois.' })
  await botao(page, 'Ver se terminou').click()
  await expect(tela(page)).toContainText('Chegou depois.')
  await expect(alerta(page)).toHaveCount(0)
})

test('API desligada: sem saber se terminou, não há nova tentativa; nada se perde', async ({ page }) => {
  let ligada = true
  await simularRodar(page, (rota) => {
    ligada = false
    return rota.abort()
  })
  await page.route(ROTA_ULTIMA, (rota) =>
    ligada ? rota.fulfill({ json: rodada() }) : rota.abort(),
  )
  await page.goto('/preparar-pedidos')
  await confirmarEnvio(page)
  await expect(alerta(page)).toContainText('não deu para saber se a preparação terminou')
  await expect(preparar(page)).toHaveCount(0)
  await expect(botao(page, 'Tentar de novo')).toHaveCount(0)
  await expect(pedidos(page)).toHaveCount(1)
  ligada = true
  await botao(page, 'Ver se terminou').click()
  await expect(botao(page, 'Tentar de novo')).toBeVisible()
})

test('incompleta: explicação e "Tentar de novo", sem parecer concluída', async ({ page }) => {
  await abrir(
    page,
    rodada({
      status: 'incompleta',
      resumo: null,
      explicacao: 'O limite de chamadas acabou.',
      rascunhos: [],
      recomendacao: null,
      pendentes_anteriores: [rascunho({ id: 3 })],
    }),
  )
  await expect(page.getByRole('heading', { name: 'A preparação não terminou' })).toBeVisible()
  await expect(tela(page)).toContainText('O limite de chamadas acabou.')
  await expect(page.getByRole('heading', { name: 'Resultado' })).toHaveCount(0)
  await expect(page.getByRole('heading', { name: 'Pendentes de preparações anteriores' })).toBeVisible()
  await expect(tela(page)).not.toContainText('Nível de serviço recomendado')
  await botao(page, 'Tentar de novo').click()
  await expect(page.getByRole('heading', { name: 'Antes de enviar' })).toBeVisible()
})

test('nenhum rascunho', async ({ page }) => {
  await abrir(page, rodada({ rascunhos: [] }))
  await expect(tela(page)).toContainText('O agente não criou nenhum pedido nesta preparação.')
  await expect(pedidos(page)).toHaveCount(0)
})

test('vários fornecedores na ordem da API, com os totais dela', async ({ page }) => {
  await abrir(
    page,
    rodada({
      rascunhos: [
        rascunho({ id: 1, fornecedor: 'F09', nome_fornecedor: 'Zeta' }),
        rascunho({ id: 2, fornecedor: 'F02', nome_fornecedor: 'Beta', riscos: [] }),
      ],
      pendentes_anteriores: [rascunho({ id: 3, nome_fornecedor: 'Antigo' })],
    }),
  )
  await expect(pedidos(page).locator('h3')).toHaveText([
    'Zeta (F09)',
    'Beta (F02)',
    'Antigo (F01)',
  ])
  const zeta = pedidos(page).nth(0)
  await expect(zeta).toContainText('Para revisar')
  await expect(zeta).toContainText(/Valor total\s*R\$\s9\.999,50/)
  await expect(zeta).toContainText(/Unidades\s*777/)
  await expect(zeta).toContainText('Justificativa Texto da IA')
  await expect(zeta).toContainText('Riscos Texto da IA')
  await expect(zeta.locator('tbody tr').getByRole('cell')).toHaveText([
    /Produto fictício\s*SKU-001/,
    /36\sun \(3\scaixas\)/,
    /R\$\s1\.500,00/,
    '01/07/2026',
    '11/07/2026',
  ])
  await expect(zeta.getByRole('link', { name: 'Produto fictício' })).toHaveAttribute(
    'href',
    '/skus/SKU-001?de=preparar-pedidos',
  )
  await expect(pedidos(page).nth(1)).toContainText('Nenhum risco apontado.')
})

test('antecipada, chega tarde e pedido para antecipar a entrega', async ({ page }) => {
  await abrir(
    page,
    rodada({
      rascunhos: [
        rascunho({
          pedido_ao_fornecedor: 'antecipar_entrega',
          itens: [
            itemDoRascunho({
              dias_antecipados: 5,
              custo_antecipacao: 12.5,
              chega_depois_da_falta: true,
              data_estoque_acaba: '2026-07-04',
            }),
          ],
        }),
      ],
    }),
  )
  await expect(pedidos(page)).toContainText('Este pedido pede ao fornecedor para antecipar a entrega.')
  await expect(pedidos(page)).toContainText(
    /Compra antecipada em 5 dias\. Custo de antecipar: R\$\s12,50\./,
  )
  await expect(pedidos(page)).toContainText('Chega depois que o estoque acaba, em 04/07/2026.')
})

test('seguradas recolhidas; recomendação e passos', async ({ page }) => {
  const s = {
    sku: 'SKU-009',
    fornecedor: 'F03',
    classe: 'B' as const,
    grupo: 'proximas' as const,
    quantidade_unidades: 10,
    valor: 320,
    data_limite: '2026-07-20',
    data_estoque_acaba: null,
    motivo: 'Ainda é cedo.',
  }
  await abrir(page, rodada({ seguradas: ['a', 'b', 'c'].map((id) => ({ ...s, id })) }))
  await expect(page.getByText('Ainda é cedo.').first()).toBeHidden()
  await page.getByText('O agente segurou 3 compras').click()
  const primeira = page.locator('.seguradas li').first()
  await expect(primeira).toContainText(/Produto\s*SKU-009\s*Comprado de\s*Fornecedor F03\s*Valor\s*R\$\s320,00/)
  await expect(primeira).toContainText(/Pedir até\s*20\/07\/2026\s*Texto da IA Ainda é cedo\./)

  const nivel = page.getByRole('region', { name: 'Nível de serviço recomendado pelo agente' })
  await expect(nivel).toContainText('98% para todos')
  await expect(nivel).toContainText('Equilíbrio entre caixa e falta.')
  await expect(nivel).toContainText('Isto não muda nada sozinho.')
  await expect(nivel.getByRole('link')).toHaveAttribute('href', '/simulador')

  await expect(page.getByText('modelo-ficticio')).toBeHidden()
  await page.getByText('Como o agente chegou aqui').click()
  await expect(page.getByText('Modelo: modelo-ficticio. Chamadas ao modelo: 2.')).toBeVisible()
  await expect(page.locator('ol li')).toHaveText([
    'Olhou as sugestões de compra: Sugestões listadas.',
    'ferramenta_nova (não deu certo): Não deu.',
    'Concluiu: Rodada concluída.',
  ])
})

test('sem recomendação', async ({ page }) => {
  await abrir(page, rodada({ recomendacao: null }))
  await expect(tela(page)).toContainText('O agente não recomendou um nível de serviço')
})

test('texto da IA com código HTML aparece como texto', async ({ page }) => {
  const mau = '<img src=x onerror="window.invadiu=1"><b>oi</b>'
  await abrir(
    page,
    rodada({
      resumo: mau,
      rascunhos: [rascunho({ justificativa: mau, riscos: [mau] })],
    }),
  )
  await expect(page.getByText(mau, { exact: true })).toHaveCount(3)
  await expect(tela(page).locator('img, b')).toHaveCount(0)
  expect(await page.evaluate(() => 'invadiu' in window)).toBe(false)
})

test('null aparece como "não foi possível calcular"', async ({ page }) => {
  const nada = null as unknown as number
  await abrir(page, rodada({ rascunhos: [rascunho({ valor_total: nada, unidades_total: nada })] }))
  await expect(pedidos(page)).toContainText(/Valor total\s*não foi possível calcular/)
  await expect(pedidos(page)).toContainText(/Unidades\s*não foi possível calcular/)
})

const ERROS_AO_RODAR: [number, string, string][] = [
  [409, 'dados_proprios_bloqueados', 'O envio de dados à IA não foi liberado'],
  [409, 'confirmacao_necessaria', 'Marque a caixa'],
  [409, 'rodada_em_andamento', 'Já há uma preparação em andamento'],
  [409, 'dados_mudaram_durante_rodada', 'Nada foi gravado: prepare de novo'],
  [429, 'limite_rodadas_espaco', 'Você já usou as suas preparações'],
  [429, 'limite_rodadas_total', 'somando todos os visitantes'],
  [429, 'ia_limite_atingido', 'O serviço de IA informou que o limite de uso dele'],
  [502, 'ia_indisponivel', 'O serviço de IA não respondeu ou recusou'],
  [503, 'ia_nao_configurada', 'A IA não está configurada neste app'],
  [403, 'origem_nao_permitida', 'Mensagem da API (origem_nao_permitida).'],
  [422, 'entrada_invalida', 'Mensagem da API (entrada_invalida).'],
  [500, 'erro_interno', 'Mensagem da API (erro_interno).'],
  [409, 'espaco_apagado', 'Mensagem da API (espaco_apagado).'],
]
for (const [status, codigo, texto] of ERROS_AO_RODAR) {
  test(`rodar, ${status} ${codigo}: explica e não apaga os rascunhos`, async ({ page }) => {
    await simularRodar(page, (rota) => rota.fulfill({ status, json: erroApi(codigo) }))
    await abrir(page)
    await confirmarEnvio(page)
    await expect(alerta(page)).toContainText(texto)
    await expect(alerta(page)).not.toContainText(/\d{1,2}:\d{2}/)
    await expect(pedidos(page)).toHaveCount(1)
    await expect(page.getByRole('checkbox')).toHaveCount(0)
  })
}

test('409 parametros_fora_dos_limites: oferece corrigir', async ({ page }) => {
  await simularRodar(page, (rota) =>
    rota.fulfill({ status: 409, json: erroApi('parametros_fora_dos_limites') }),
  )
  await abrir(page)
  await confirmarEnvio(page)
  await expect(page.getByRole('link', { name: 'Corrigir parâmetros' })).toBeVisible()
})

for (const [codigo, destino, situacao] of [
  ['dados_nao_carregados', '/arquivos', vazia],
  ['parametros_ausentes', '/parametros', comDados],
] as const) {
  test(`rodar, 409 ${codigo}: leva para ${destino}`, async ({ page }) => {
    await page.route(
      (url) => url.pathname === '/api/parametros',
      (rota) => rota.fulfill({ json: { definidos: false } }),
    )
    await simularRodar(page, async (rota) => {
      await simularSituacao(page, situacao)
      await rota.fulfill({ status: 409, json: erroApi(codigo) })
    })
    await abrir(page, null)
    await confirmarEnvio(page)
    await expect(page).toHaveURL(destino)
  })
}

test('aprovar e descartar: confirmação, resposta da API e situações', async ({ page }) => {
  let status = 'pendente'
  const enviados: string[] = []
  await page.route(ROTA_RASCUNHO, (rota) => {
    status = rota.request().postDataJSON().status
    enviados.push(status)
    return rota.fulfill({ json: rascunho({ status: status as 'aprovado' }) })
  })
  await abrir(page)
  await botao(page, 'Aprovar: Fornecedor Alfa').click()
  await expect(pedidos(page).locator('.situacao')).toHaveText('Aprovado')
  await expect(page.getByRole('status').filter({ hasText: 'aprovado' })).toBeVisible()
  await expect(botao(page, 'Aprovar: Fornecedor Alfa')).toHaveCount(0)

  await botao(page, 'Descartar: Fornecedor Alfa').click()
  await expect(page.getByRole('alertdialog')).toContainText('Não dá para voltar atrás.')
  await page.keyboard.press('Escape')
  await expect(botao(page, 'Descartar: Fornecedor Alfa')).toBeFocused()
  expect(enviados).toEqual(['aprovado'])

  await botao(page, 'Descartar: Fornecedor Alfa').click()
  await botao(page, 'Descartar pedido').click()
  await expect(pedidos(page).locator('.situacao')).toHaveText('Descartado')
  await expect(pedidos(page).locator('h3')).toBeFocused()
  await expect(pedidos(page).getByRole('button')).toHaveCount(0)
  expect(enviados).toEqual(['aprovado', 'descartado'])
})

test('substituído aparece como tal, sem botões', async ({ page }) => {
  await abrir(page, rodada({ rascunhos: [rascunho({ status: 'substituido' })] }))
  await expect(pedidos(page).locator('.situacao')).toHaveText('Substituído')
  await expect(pedidos(page).getByRole('button')).toHaveCount(0)
})

test('uma decisão por vez, sem clique duplo', async ({ page }) => {
  const { espera, abrir: liberar } = porta()
  let chamadas = 0
  await page.route(ROTA_RASCUNHO, async (rota) => {
    chamadas++
    await espera
    await rota.fulfill({ json: rascunho({ status: 'aprovado' }) })
  })
  await abrir(
    page,
    rodada({ rascunhos: [rascunho(), rascunho({ id: 2, nome_fornecedor: 'Beta' })] }),
  )
  await botao(page, 'Aprovar: Fornecedor Alfa').dblclick()
  await expect(botao(page, 'Aprovar: Beta')).toBeDisabled()
  await expect(botao(page, 'Descartar: Beta')).toBeDisabled()
  liberar()
  await expect(botao(page, 'Aprovar: Beta')).toBeEnabled()
  expect(chamadas).toBe(1)
})

const ERROS_AO_DECIDIR: [number, string, string][] = [
  [409, 'rascunho_desatualizado', 'Prepare os pedidos de novo.'],
  [409, 'rascunho_indisponivel', 'descartado ou substituído'],
  [409, 'compra_anterior_pendente', 'Aprove antes a compra anterior do mesmo produto.'],
  [409, 'compra_posterior_aprovada', 'Descarte antes a compra posterior'],
  [409, 'rodada_em_andamento', 'Espere terminar'],
  [404, 'rascunho_nao_encontrado', 'não existe mais'],
  [409, 'dados_nao_carregados', 'Mensagem da API (dados_nao_carregados).'],
  [403, 'origem_nao_permitida', 'Mensagem da API (origem_nao_permitida).'],
  [422, 'entrada_invalida', 'Mensagem da API (entrada_invalida).'],
  [500, 'erro_interno', 'Mensagem da API (erro_interno).'],
  [0, 'api_desligada', 'Atualize a tela para ver como ficou.'],
]
for (const [status, codigo, texto] of ERROS_AO_DECIDIR) {
  test(`decidir, ${codigo}: diz o que fazer e o rascunho fica`, async ({ page }) => {
    await page.route(ROTA_RASCUNHO, (rota) =>
      status ? rota.fulfill({ status, json: erroApi(codigo) }) : rota.abort(),
    )
    await abrir(page)
    await botao(page, 'Aprovar: Fornecedor Alfa').click()
    await expect(pedidos(page).getByRole('alert')).toContainText(texto)
    await expect(pedidos(page).locator('.situacao')).toHaveText('Para revisar')
    await botao(page, 'Atualizar a tela').click()
    await expect(alerta(page)).toHaveCount(0)
  })
}

test('atualizar a tela que falha não apaga os rascunhos', async ({ page }) => {
  let consultas = 0
  await page.route(ROTA_ULTIMA, (rota) =>
    ++consultas === 1
      ? rota.fulfill({ json: rodada() })
      : rota.fulfill({ status: 500, json: erroApi('erro_interno') }),
  )
  await page.route(ROTA_RASCUNHO, (rota) =>
    rota.fulfill({ status: 409, json: erroApi('rascunho_indisponivel') }),
  )
  await page.goto('/preparar-pedidos')
  await botao(page, 'Aprovar: Fornecedor Alfa').click()
  await botao(page, 'Atualizar a tela').click()
  await expect(alerta(page)).toContainText('Os pedidos abaixo são os de antes.')
  await expect(pedidos(page)).toHaveCount(1)
})

for (const permitido of [true, false]) {
  test(`copiar a mensagem: ${permitido ? 'permitido' : 'negado'}`, async ({ page }) => {
    await page.addInitScript((pode) => {
      Object.defineProperty(navigator, 'clipboard', {
        value: {
          writeText: (t: string) => {
            if (!pode) return Promise.reject(new Error('negado'))
            ;(window as unknown as { copiado: string }).copiado = t
            return Promise.resolve()
          },
        },
      })
    }, permitido)
    await page.route(ROTA_MENSAGEM, (rota) =>
      rota.fulfill({ json: { texto: 'Linha um\nLinha <b>dois</b>' } }),
    )
    await abrir(page, rodada({ rascunhos: [rascunho({ status: 'aprovado' })] }))
    await botao(page, 'Ver mensagem: Fornecedor Alfa').click()
    const texto = page.getByRole('textbox', { name: 'Mensagem para Fornecedor Alfa' })
    await expect(texto).toHaveValue('Linha um\nLinha <b>dois</b>')
    await expect(texto).not.toBeEditable()
    await expect(tela(page)).toContainText('quem manda ao fornecedor é você')
    await botao(page, 'Copiar mensagem').click()
    if (permitido) {
      await expect(page.getByText('Mensagem copiada.')).toBeVisible()
      expect(await page.evaluate(() => (window as unknown as { copiado: string }).copiado)).toBe(
        'Linha um\nLinha <b>dois</b>',
      )
    } else {
      await expect(page.getByText('copie à mão')).toBeVisible()
      await expect(texto).toBeFocused()
      const selecionado = await texto.evaluate(
        (e: HTMLTextAreaElement) => e.value.slice(e.selectionStart, e.selectionEnd),
      )
      expect(selecionado).toBe('Linha um\nLinha <b>dois</b>')
    }
  })
}

test('pendente não tem "Ver mensagem"; falha ao buscar a mensagem explica', async ({ page }) => {
  await page.route(ROTA_MENSAGEM, (rota) =>
    rota.fulfill({ status: 409, json: erroApi('rascunho_indisponivel') }),
  )
  await abrir(
    page,
    rodada({
      rascunhos: [rascunho(), rascunho({ id: 2, nome_fornecedor: 'Beta', status: 'aprovado' })],
    }),
  )
  await expect(botao(page, 'Ver mensagem: Fornecedor Alfa')).toHaveCount(0)
  await botao(page, 'Ver mensagem: Beta').click()
  await expect(alerta(page)).toContainText('descartado ou substituído')
})

test('o link do produto abre a ficha, que volta para cá', async ({ page }) => {
  await simularFicha(page, ficha())
  await abrir(page)
  await page.getByRole('link', { name: 'Produto fictício' }).click()
  await page.getByRole('link', { name: 'Voltar para Preparar pedidos' }).click()
  await expect(pedidos(page)).toHaveCount(1)
})

test('tudo pelo teclado', async ({ page }) => {
  let feita: RodadaDoAgente | null = null
  await simularRodar(page, (rota) => {
    feita = rodada()
    return rota.fulfill({ json: feita })
  })
  await page.route(ROTA_RASCUNHO, (rota) =>
    rota.fulfill({ json: rascunho({ status: 'aprovado' }) }),
  )
  await page.route(ROTA_MENSAGEM, (rota) => rota.fulfill({ json: { texto: 'Texto' } }))
  await simularUltima(page, () => feita)
  await page.goto('/preparar-pedidos')
  await expect(preparar(page)).toBeVisible()
  await irAte(page, preparar(page))
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { name: 'Antes de enviar' })).toBeFocused()
  await irAte(page, caixa(page))
  await page.keyboard.press('Space')
  await irAte(page, enviar(page))
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { name: 'Resultado' })).toBeFocused()
  await irAte(page, botao(page, 'Aprovar: Fornecedor Alfa'))
  await page.keyboard.press('Enter')
  await expect(botao(page, 'Ver mensagem: Fornecedor Alfa')).toBeVisible()
  await irAte(page, botao(page, 'Ver mensagem: Fornecedor Alfa'))
  await page.keyboard.press('Enter')
  await irAte(page, botao(page, 'Copiar mensagem'))
  await irAte(page, page.getByText('Como o agente chegou aqui'))
  await page.keyboard.press('Enter')
  await expect(page.getByText(/Modelo:/)).toBeVisible()
})

test.describe('tela de 360px', () => {
  test.use({ viewport: { width: 360, height: 720 } })

  test('tudo vira blocos, sem rolar para o lado', async ({ page }) => {
    const longo = 'x'.repeat(120)
    await page.route(ROTA_MENSAGEM, (rota) => rota.fulfill({ json: { texto: longo } }))
    await abrir(
      page,
      rodada({
        resumo: longo,
        modelo: longo,
        rascunhos: [
          rascunho({
            status: 'aprovado',
            nome_fornecedor: longo,
            justificativa: longo,
            riscos: [longo],
            valor_total: 9_999_999_999.99,
            itens: [itemDoRascunho({ descricao: longo, sku: 'S'.repeat(64) })],
          }),
        ],
        seguradas: [
          {
            id: 'a',
            sku: 'S'.repeat(64),
            fornecedor: 'F'.repeat(64),
            classe: 'A',
            grupo: 'agora',
            quantidade_unidades: 1,
            valor: 9_999_999_999.99,
            data_limite: '2026-07-01',
            data_estoque_acaba: null,
            motivo: longo,
          },
        ],
        passos: [{ chamada: 1, ferramenta: longo, ok: true, resumo: longo }],
      }),
    )
    await expect(page.locator('tbody tr')).toHaveCSS('display', 'block')
    await page.locator('summary').nth(0).click()
    await page.locator('summary').nth(1).click()
    await page.getByRole('button', { name: /^Ver mensagem/ }).click()
    await preparar(page).click()
    expect(await sobraLateral(page)).toBeLessThanOrEqual(0)
  })
})

const antigo = (mudancas = {}) =>
  rascunho({
    id: 9,
    nome_fornecedor: 'Gama',
    status: 'aprovado',
    decidido_em: '2026-07-01T01:30:00Z',
    ...mudancas,
  })

test('"Aprovados antes": recolhido, na ordem da API, com mensagem e descarte', async ({ page }) => {
  await page.route(ROTA_MENSAGEM, (rota) => rota.fulfill({ json: { texto: 'Pedido antigo' } }))
  await page.route(ROTA_RASCUNHO, (rota) =>
    rota.fulfill({ json: antigo({ status: 'descartado' }) }),
  )
  await abrir(page, rodada({ aprovados_anteriores: [antigo(), antigo({ id: 3, nome_fornecedor: 'Delta' })] }))
  const grupo = page.locator('details', { hasText: 'Aprovados antes' })
  await expect(grupo.locator('article')).toHaveCount(2)
  await expect(grupo.locator('article').first()).toBeHidden()
  await grupo.locator('summary').click()
  await expect(grupo.locator('h3')).toHaveText(['Gama (F01)', 'Delta (F01)'])
  await expect(botao(page, 'Aprovar: Gama')).toHaveCount(0)
  await botao(page, 'Ver mensagem: Gama').click()
  await expect(page.getByRole('textbox')).toHaveValue('Pedido antigo')
  await botao(page, 'Descartar: Gama').click()
  await botao(page, 'Descartar pedido').click()
  await expect(grupo.locator('h3')).toHaveText(['Delta (F01)'])
})

test('descartar um aprovado antigo com os dados mudados: fica aprovado e explica', async ({
  page,
}) => {
  await page.route(ROTA_RASCUNHO, (rota) =>
    rota.fulfill({ status: 409, json: erroApi('rascunho_desatualizado') }),
  )
  await abrir(page, rodada({ aprovados_anteriores: [antigo()] }))
  await page.getByText('Aprovados antes', { exact: true }).click()
  await botao(page, 'Descartar: Gama').click()
  await botao(page, 'Descartar pedido').click()
  await expect(alerta(page)).toContainText('não pode mais ser descartado. Ele continua aprovado.')
  await expect(page.locator('details .situacao')).toHaveText(/^Aprovado em /)
  await expect(botao(page, 'Ver mensagem: Gama')).toBeVisible()
})

test('decidir um pedido de antes: ele muda de seção, como ao recarregar', async ({ page }) => {
  await page.route(ROTA_RASCUNHO, (rota) => {
    const id = Number(rota.request().url().split('/').pop())
    const { status } = rota.request().postDataJSON()
    return rota.fulfill({ json: rascunho({ id, nome_fornecedor: `F${id}`, status }) })
  })
  const pendente = (id: number) => rascunho({ id, nome_fornecedor: `F${id}` })
  await abrir(page, rodada({ rascunhos: [], pendentes_anteriores: [pendente(3), pendente(4)] }))
  const pendentes = page.getByRole('heading', { name: 'Pendentes de preparações anteriores' })
  const aprovados = page.locator('details', { hasText: 'Aprovados antes' })

  await botao(page, 'Aprovar: F3').click()
  await expect(pedidos(page).filter({ visible: true }).locator('h3')).toHaveText(['F4 (F01)'])
  await expect(aprovados.locator('h3')).toHaveText(['F3 (F01)'])
  const aviso = page.getByText('Pedido para F3: aprovado. Agora está em “Aprovados antes”.')
  await expect(aviso).toBeVisible()
  await expect(aviso).toBeFocused()

  await botao(page, 'Descartar: F4').click()
  await botao(page, 'Descartar pedido').click()
  await expect(pendentes).toHaveCount(0)
  await expect(page.getByText('Pedido para F4: descartado.')).toBeFocused()

  await aprovados.locator('summary').click()
  await botao(page, 'Descartar: F3').click()
  await botao(page, 'Descartar pedido').click()
  await expect(aprovados).toHaveCount(0)
  await expect(pedidos(page)).toHaveCount(0)
})

test('sem aprovados de antes, o grupo não aparece', async ({ page }) => {
  await abrir(page)
  await expect(tela(page)).not.toContainText('Aprovados antes')
})

test.describe('navegador em São Paulo, horário vindo em UTC', () => {
  test.use({ timezoneId: 'America/Sao_Paulo' })

  // 01:30 em UTC ainda é o dia anterior em São Paulo.
  test('a hora e o dia são os de quem está vendo', async ({ page }) => {
    await abrir(
      page,
      rodada({ iniciada_em: '2026-07-01T01:30:00Z', aprovados_anteriores: [antigo()] }),
    )
    await expect(tela(page)).toContainText(/Preparação de 30\/06\/2026,? 22:30\./)
    await page.getByText('Aprovados antes', { exact: true }).click()
    await expect(tela(page)).toContainText(/Aprovado em 30\/06\/2026,? 22:30/)
  })
})

test('nos passos, nomes no lugar dos códigos internos', async ({ page }) => {
  const passo = (resumo: string) => ({ chamada: 1, ferramenta: 'concluir', ok: true, resumo })
  await abrir(
    page,
    rodada({
      passos: [
        passo('Cenário uniforme_0.98 recomendado.'),
        passo('SKU-004#1 segurada.'),
        passo('Ficaram de fora: SKU-004#2, SKU-099#1.'),
        passo('Cenário uniforme_0.975 recomendado.'),
      ],
    }),
  )
  await page.getByText('Como o agente chegou aqui').click()
  await expect(page.locator('ol li')).toHaveText([
    'Concluiu: Cenário 98% para todos recomendado.',
    'Concluiu: Produto Quatro segurada.',
    'Concluiu: Ficaram de fora: Produto Quatro, SKU-099.',
    'Concluiu: Cenário 97,5% para todos recomendado.',
  ])
})

for (const { emUso, texto, ausente } of [
  { emUso: true, texto: /Manter o atual\s*Nível em uso na hora da preparação:/, ausente: 'Mudar para' },
  { emUso: false, texto: /Mudar para 98% para todos/, ausente: 'Manter o atual' },
]) {
  test(`posição sobre o nível: ${emUso ? 'manter' : 'mudar'}`, async ({ page }) => {
    const r = rodada()
    await abrir(page, rodada({ recomendacao: { ...r.recomendacao!, em_uso: emUso } }))
    const nivel = page.getByRole('region', { name: 'Nível de serviço recomendado pelo agente' })
    await expect(nivel).toContainText(texto)
    await expect(nivel).not.toContainText(ausente)
  })
}

test('incompleta com pedido pronto: mostra o pedido, a explicação e o nível', async ({ page }) => {
  await abrir(
    page,
    rodada({ status: 'incompleta', resumo: null, explicacao: 'Os pedidos foram guardados.' }),
  )
  await expect(page.getByRole('heading', { name: 'A preparação não terminou' })).toBeVisible()
  await expect(tela(page)).toContainText('Os pedidos foram guardados.')
  await expect(pedidos(page)).toHaveCount(1)
  await expect(botao(page, 'Aprovar: Fornecedor Alfa')).toBeVisible()
  await expect(tela(page)).toContainText('Nível de serviço recomendado pelo agente')
})

for (const { nome, niveis, linha } of [
  { nome: 'para todos', niveis: { A: 0.99, B: 0.99, C: 0.99 }, linha: 'O Simulador indica 99% para todos, pelo maior ganho líquido.' },
  { nome: 'por classe', niveis: { A: 0.98, B: 0.95, C: 0.9 }, linha: 'O Simulador indica por classe: A 98%, B 95%, C 90%, pelo maior ganho líquido.' },
  { nome: 'igual ao do Simulador', niveis: null, linha: null },
]) {
  test(`linha do Simulador: ${nome}`, async ({ page }) => {
    const r = rodada()
    await abrir(page, rodada({ recomendacao: { ...r.recomendacao!, niveis_do_simulador: niveis } }))
    const nivel = page.getByRole('region', { name: 'Nível de serviço recomendado pelo agente' })
    await expect(nivel).toContainText('98% para todos')
    if (linha) await expect(nivel).toContainText(linha)
    else await expect(nivel).not.toContainText('O Simulador indica')
  })
}

test('o que o app calculou aparece separado do que a IA escreveu', async ({ page }) => {
  const r = rodada()
  await abrir(
    page,
    rodada({
      resumo_do_app: ['Principal risco, na escolha do agente: SKU-001. Folga curta.'],
      rascunhos: [
        rascunho({
          riscos: [{ id: 'SKU-001#1', sku: 'SKU-001', codigo: 'x', texto: 'Folga curta.' }],
        }),
      ],
      recomendacao: {
        ...r.recomendacao!,
        niveis_do_simulador: { A: 0.99, B: 0.99, C: 0.99 },
        comparacao_com_o_simulador: ['Margem perdida estimada em 90 dias: R$ 1,00 a mais.'],
      },
    }),
  )
  await expect(pedidos(page)).toContainText('Riscos Calculado pelo app')
  await expect(pedidos(page)).toContainText('SKU-001. Folga curta.')
  await expect(pedidos(page)).toContainText('Justificativa Texto da IA')
  await expect(tela(page)).toContainText(/Calculado pelo app\s*Principal risco/)
  const nivel = page.getByRole('region', { name: 'Nível de serviço recomendado pelo agente' })
  await expect(nivel).toContainText(/Calculado pelo app\s*Margem perdida estimada em 90 dias/)
  await expect(nivel).toContainText(/Opinião da IA\s*Equilíbrio entre caixa e falta\./)
})

for (const { nome, emUso, doApp } of [
  { nome: 'manter, texto da IA', emUso: true, doApp: false },
  { nome: 'trocar, frase do app', emUso: false, doApp: true },
]) {
  test(`nível em uso e escolhido, escritos pela tela: ${nome}`, async ({ page }) => {
    const r = rodada()
    const todos = (n: number) => ({ A: n, B: n, C: n })
    await abrir(
      page,
      rodada({
        recomendacao: {
          ...r.recomendacao!,
          em_uso: emUso,
          niveis: todos(emUso ? 0.99 : 0.95),
          niveis_em_uso: todos(0.99),
          justificativa_do_app: doApp,
          justificativa: 'Texto da justificativa.',
        },
      }),
    )
    const nivel = page.getByRole('region', { name: 'Nível de serviço recomendado pelo agente' })
    await expect(nivel).toContainText('Nível em uso na hora da preparação: 99% para todos.')
    await expect(nivel).toContainText(`Nível escolhido pelo agente: ${emUso ? 99 : 95}% para todos.`)
    await expect(nivel).toContainText(
      new RegExp(`${doApp ? 'Calculado pelo app' : 'Opinião da IA'}\\s*Texto da justificativa\\.`),
    )
    if (doApp) await expect(nivel).not.toContainText('Opinião da IA')
  })
}

test('preparação antiga continua abrindo, com os riscos marcados como texto da IA', async ({
  page,
}) => {
  const antiga = rodada()
  delete (antiga as Partial<typeof antiga>).resumo_do_app
  delete (antiga.recomendacao as { comparacao_com_o_simulador?: string[] })
    .comparacao_com_o_simulador
  await abrir(page, antiga)
  await expect(pedidos(page)).toContainText('Riscos Texto da IA')
  await expect(pedidos(page)).toContainText('O fornecedor pode atrasar.')
  await expect(tela(page)).not.toContainText('Calculado pelo app')
})
