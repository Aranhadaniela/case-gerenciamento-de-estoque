// Visão geral: uma resposta fictícia e a API simulada dela. Os tipos acusam se o formato mudar.
import type { Page, Route } from '@playwright/test'
import type { VisaoGeral } from '../../src/tipos/api'

const periodo = {
  skus: 4,
  dias_ruptura: 20,
  dias_sem_estimativa: 0,
  unidades_perdidas: 80,
  receita_perdida: 5400.5,
  margem_perdida: 2100,
}

export const visaoGeral: VisaoGeral = {
  data_referencia: '2026-06-30',
  skus: 30,
  capital_em_estoque: {
    total: 167200,
    partes: [
      { codigo: 'giro_normal', skus: 18, capital: 69487.6 },
      { codigo: 'descontinuado_com_estoque', skus: 2, capital: 12000 },
      { codigo: 'sem_venda_90_dias', skus: 3, capital: 25712.4 },
      { codigo: 'cobertura_acima_do_limite', skus: 5, capital: 60000 },
      { codigo: 'nao_avaliado', skus: 1, capital: 0 },
    ],
    itens_novos: { skus: 0, capital: 0 },
    skus_sem_leitura: 0,
  },
  estoque_parado: {
    skus_parados: 10,
    capital_parado: 97712.4,
    capital_para_decidir: 80000,
    excedente_valor: 0,
    custo_anual_manter: 0,
    decididos: 2,
    para_decidir: 8,
    por_motivo: [],
    por_categoria: [],
    por_fornecedor: [],
  },
  ruptura: { ultimos_90_dias: periodo, historico: periodo, observacao: 'Estimativa.' },
  compras: {
    orcamento: 50000,
    valor_usado: 30000,
    saldo: 20000,
    necessidade_total: 40000,
    agora: {
      sugestoes: 5,
      unidades: 300,
      valor: 18250.75,
      data_limite: '2026-07-02',
      chegam_depois_da_falta: 2,
      ja_aprovadas: 0,
    },
    proximas_sugestoes: 0,
    proximas_valor: 0,
    fora_sugestoes: 0,
    fora_valor: 0,
    observacao: '',
  },
  skus_no_ponto_de_pedido: { quantidade: 5, observacao: '' },
}

/** Uma cópia para o teste mudar à vontade. */
export const outraVisao = (mudar: (v: VisaoGeral) => void): VisaoGeral => {
  const copia = structuredClone(visaoGeral)
  mudar(copia)
  return copia
}

export const ROTA_VISAO = (url: URL) => url.pathname === '/api/visao-geral'

export const simularVisao = (page: Page, corpo: object = visaoGeral) =>
  page.route(ROTA_VISAO, (rota: Route) => rota.fulfill({ json: corpo }))
