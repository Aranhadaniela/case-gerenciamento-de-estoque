// Agente: uma rodada fictícia e a API simulada. Os tipos acusam se o formato mudar.
import type { Page, Route } from '@playwright/test'
import type { ItemDoRascunho, Rascunho, RodadaDoAgente } from '../../src/tipos/api'

export const itemDoRascunho = (mudancas: Partial<ItemDoRascunho> = {}): ItemDoRascunho => ({
  id: 'SKU-001#1',
  sku: 'SKU-001',
  descricao: 'Produto fictício',
  marca: 'Marca fictícia',
  classe: 'A',
  grupo: 'agora',
  quantidade_unidades: 36,
  caixas: 3,
  valor: 1500,
  margem_protegida: 400,
  data_pedido: '2026-07-01',
  chegada_prevista: '2026-07-11',
  data_original: '2026-07-01',
  chegada_original: '2026-07-11',
  dias_antecipados: 0,
  custo_antecipacao: 0,
  data_estoque_acaba: null,
  chega_depois_da_falta: false,
  ...mudancas,
})

/** Os totais são inventados de propósito: a tela não pode somar por conta própria. */
export const rascunho = (mudancas: Partial<Rascunho> = {}): Rascunho => ({
  id: 1,
  rodada_id: 7,
  fornecedor: 'F01',
  nome_fornecedor: 'Fornecedor Alfa',
  status: 'pendente',
  justificativa: 'Juntar as compras deste fornecedor.',
  riscos: ['O fornecedor pode atrasar.'],
  pedido_ao_fornecedor: 'nenhum',
  data_pedido: '2026-07-01',
  decidido_em: null,
  valor_total: 9999.5,
  unidades_total: 777,
  custo_antecipacao_total: 0,
  itens: [itemDoRascunho()],
  ...mudancas,
})

export const rodada = (mudancas: Partial<RodadaDoAgente> = {}): RodadaDoAgente => ({
  id: 7,
  iniciada_em: '2026-07-01T09:30:00',
  duracao_segundos: 12,
  modelo: 'modelo-ficticio',
  status: 'concluida',
  chamadas: 2,
  data_referencia: '2026-06-30',
  resumo: 'Pedidos preparados para revisão.',
  explicacao: null,
  resumo_do_app: [],
  passos: [
    { chamada: 1, ferramenta: 'listar_compras', ok: true, resumo: 'Sugestões listadas.' },
    { chamada: 2, ferramenta: 'ferramenta_nova', ok: false, resumo: 'Não deu.' },
    { chamada: 2, ferramenta: 'concluir', ok: true, resumo: 'Rodada concluída.' },
  ],
  rascunhos: [rascunho()],
  pendentes_anteriores: [],
  aprovados_anteriores: [],
  seguradas: [],
  recomendacao: {
    cenario: 'uniforme_0.98',
    justificativa: 'Equilíbrio entre caixa e falta.',
    niveis: { A: 0.98, B: 0.98, C: 0.98 },
    em_uso: false,
    justificativa_do_app: false,
    comparacao_com_o_simulador: [],
    total: {},
    diferenca_vs_em_uso: {},
    compras_90_dias: {},
  },
  ja_aprovadas: [],
  ...mudancas,
})

export const ROTA_ULTIMA = (url: URL) => url.pathname === '/api/agente/rodadas/ultima'
export const ROTA_RODAR = (url: URL) => url.pathname === '/api/agente/rodadas'
export const ROTA_RASCUNHO = (url: URL) => /^\/api\/agente\/rascunhos\/\d+$/.test(url.pathname)
export const ROTA_MENSAGEM = (url: URL) => url.pathname.endsWith('/mensagem')

/** `atual` pode mudar durante o teste. Devolve quantas vezes a última rodada foi consultada. */
export async function simularUltima(page: Page, atual: () => RodadaDoAgente | null) {
  const pedidos: number[] = []
  // Os nomes dos produtos, para os passos do agente.
  await page.route(
    (url) => url.pathname === '/api/skus',
    (rota: Route) => rota.fulfill({ json: [{ sku: 'SKU-004', descricao: 'Produto Quatro' }] }),
  )
  await page.route(ROTA_ULTIMA, (rota: Route) => {
    pedidos.push(pedidos.length + 1)
    // fulfill com json: null mandaria um corpo vazio.
    return rota.fulfill({ contentType: 'application/json', body: JSON.stringify(atual()) })
  })
  return pedidos
}
