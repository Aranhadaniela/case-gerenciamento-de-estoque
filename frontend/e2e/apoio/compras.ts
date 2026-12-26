// Compras: sugestões fictícias e a API simulada. Os tipos acusam se o formato mudar.
import type { Page, Route } from '@playwright/test'
import type { ComprasSugeridas, Sugestao } from '../../src/tipos/api'

export const sugestao = (mudancas: Partial<Sugestao> = {}): Sugestao => ({
  sku: 'SKU-001',
  descricao: 'Produto fictício',
  categoria: 'Categoria',
  fornecedor: 'F01',
  classe: 'A',
  grupo: 'agora',
  motivo_orcamento: null,
  ja_aprovada: false,
  ordem_aprovacao: 1,
  data_limite: '2026-07-01',
  chegada_prevista: '2026-07-11',
  data_estoque_acaba: null,
  chega_depois_da_falta: false,
  quantidade_unidades: 30,
  caixas: null,
  unidades_por_caixa: null,
  unidade_compra: 'un',
  valor: 1500,
  unidades_protegidas: 20,
  margem_protegida: 400,
  prioridade: 0.3,
  motivo: {
    codigo: 'ponto_de_pedido',
    posicao: 5,
    ponto_pedido: 10,
    lead_time_dias: 10,
    revisao_dias: 14,
    campanhas: [],
  },
  alertas: [],
  ...mudancas,
})

/** Os totais são inventados de propósito: a tela não pode somar por conta própria. */
export function compras(
  sugestoes: Sugestao[] = [],
  mudar: (c: ComprasSugeridas) => void = () => {},
): ComprasSugeridas {
  const grupo = (nome: Sugestao['grupo'], valor: number) => ({
    sugestoes: sugestoes.filter((s) => s.grupo === nome).length,
    unidades: 0,
    valor,
  })
  const totais = {
    orcamento: 100000,
    valor_usado: 80000,
    saldo: 20000,
    necessidade_total: 90000,
    margem_protegida: 0,
    margem_em_risco: 0,
    sugestoes: sugestoes.length,
    grupos: {
      agora: grupo('agora', 11111.11),
      proximas: grupo('proximas', 22222.22),
      fora_do_orcamento: grupo('fora_do_orcamento', 33333.33),
    },
  }
  const corpo: ComprasSugeridas = {
    data_referencia: '2026-06-30',
    totais,
    totais_filtro: structuredClone(totais),
    sugestoes,
    nao_avaliados: [],
    pedidos_aprovados_antes_da_mudanca: 0,
    fatores_campanha: [],
    alertas: [],
    pedidos_em_aberto: { pedidos: 0, unidades: 0, valor: 0, atrasados: 0 },
    descontinuados_ignorados: 0,
    observacao: '',
  }
  mudar(corpo)
  return corpo
}

export const ROTA_COMPRAS = (url: URL) => url.pathname === '/api/compras-sugeridas'
export const ROTA_PLANILHA = (url: URL) => url.pathname === '/api/compras-sugeridas/planilha'

export const simularCompras = (page: Page, corpo: object = compras()) =>
  page.route(ROTA_COMPRAS, (rota: Route) => rota.fulfill({ json: corpo }))
