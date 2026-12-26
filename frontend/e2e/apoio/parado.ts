// Estoque parado: itens fictícios e a API simulada, que guarda as decisões. Os tipos acusam se o
// formato mudar.
import type { Page, Route } from '@playwright/test'
import type { DecisaoEntrada, EstoqueParado, ItemParado } from '../../src/tipos/api'

export const item = (mudancas: Partial<ItemParado> = {}): ItemParado => ({
  sku: 'SKU-001',
  descricao: 'Produto fictício',
  categoria: 'Categoria',
  fornecedor: 'F01',
  classe: 'C',
  status_sku: 'ativo',
  motivo: 'sem_venda_90_dias',
  cobertura_dias: null,
  estoque_atual: 40,
  capital: 1000,
  excedente_unidades: 40,
  excedente_valor: 1000,
  custo_anual_manter: 240,
  acao_sugerida: 'liquidar',
  custo_unitario: 25,
  preco_venda: 50,
  preco_minimo: 35,
  abaixo_do_custo: false,
  item_novo: false,
  dias_sem_venda: 100,
  ultima_venda: '2026-03-22',
  decisao: 'pendente',
  observacao_decisao: '',
  ...mudancas,
})

/** Os valores dos totais são inventados de propósito: a tela não pode somar por conta própria. */
export function parado(
  itens: ItemParado[] = [],
  mudar: (e: EstoqueParado) => void = () => {},
): EstoqueParado {
  const decididos = itens.filter((i) => i.decisao === 'decidido').length
  const motivo = { skus: 0, capital: 0, excedente_valor: 0, custo_anual_manter: 0 }
  const totais = {
    skus_parados: itens.length,
    capital_dos_skus_parados: 98765.43,
    excedente_total: 1,
    custo_anual_manter: 12345.67,
    por_motivo: {
      descontinuado_com_estoque: motivo,
      sem_venda_90_dias: motivo,
      cobertura_acima_do_limite: motivo,
    },
    skus_item_novo: 0,
    capital_item_novo: 0,
    skus_preco_minimo_abaixo_do_custo: 0,
    nao_avaliados: { skus: 0, capital: 0 },
    decisoes: { para_decidir: itens.length - decididos, decididos },
  }
  const corpo: EstoqueParado = {
    data_referencia: '2026-06-30',
    totais,
    totais_filtro: structuredClone(totais),
    itens,
    nao_avaliados: [],
  }
  mudar(corpo)
  return corpo
}

export const ROTA_PARADO = (url: URL) => url.pathname === '/api/estoque-parado'
export const ROTA_DECISAO = (url: URL) => url.pathname.startsWith('/api/estoque-parado/')

/** Responde a lista e grava as decisões nela. Devolve o que foi pedido. */
export async function simularParado(
  page: Page,
  itens: ItemParado[] = [item()],
  mudar: (e: EstoqueParado) => void = () => {},
) {
  const enviados: { sku: string; corpo: DecisaoEntrada }[] = []
  const consultas: string[] = []
  await page.route(ROTA_PARADO, (rota: Route) => {
    consultas.push(new URL(rota.request().url()).search)
    const corpo = parado(itens, mudar)
    // Com o filtro, o total é o do que ainda não tem decisão: outro valor, para a tela não trocar os dois.
    if (rota.request().url().includes('decisao=para_decidir')) {
      corpo.totais_filtro.capital_dos_skus_parados = 55555.55
    }
    return rota.fulfill({ json: corpo })
  })
  await page.route(ROTA_DECISAO, (rota: Route) => {
    const sku = decodeURIComponent(new URL(rota.request().url()).pathname.split('/').pop()!)
    const corpo = rota.request().postDataJSON() as DecisaoEntrada
    enviados.push({ sku, corpo })
    const alvo = itens.find((i) => i.sku === sku)
    if (alvo) Object.assign(alvo, { decisao: corpo.status, observacao_decisao: corpo.observacao })
    return rota.fulfill({ json: { sku, ...corpo } })
  })
  return { enviados, consultas }
}
