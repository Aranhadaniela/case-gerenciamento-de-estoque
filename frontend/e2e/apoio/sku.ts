// Ficha do SKU: uma resposta fictícia e a API simulada dela. Os tipos acusam se o formato mudar.
import type { Page, Route } from '@playwright/test'
import type { DetalheSku, DiaSerie } from '../../src/tipos/api'

export const dia = (n: number, mudancas: Partial<DiaSerie> = {}): DiaSerie => ({
  data: new Date(Date.UTC(2026, 3, 2 + n)).toISOString().slice(0, 10),
  estoque: 100,
  origem: 'lido',
  unidades_vendidas: 2,
  ruptura: false,
  campanha: false,
  ...mudancas,
})

export function ficha(mudar: (d: DetalheSku) => void = () => {}): DetalheSku {
  const corpo: DetalheSku = {
    data_referencia: '2026-06-30',
    cadastro: {
      sku: 'SKU-001',
      descricao: 'Produto fictício',
      marca: 'Marca X',
      categoria: 'Categoria Y',
      status: 'ativo',
      fornecedor: 'F01',
      custo_unitario: 10,
      preco_venda: 20,
      unidade_compra: 'un',
      moq: 12,
    },
    calculo: {
      abc: {
        janela_inicio: '2026-01-02',
        janela_fim: '2026-06-30',
        dias_janela: 180,
        receita_do_sku: 5000,
        receita_total: 100000,
        fracao_acumulada_antes: 0.25,
        corte_a: 0.8,
        corte_b: 0.95,
        classe: 'A',
      },
      demanda: {
        janela_inicio: '2026-04-02',
        janela_fim: '2026-06-30',
        dias_na_janela: 90,
        dias_validos: 80,
        dias_excluidos: { sem_leitura: 0, ajustado: 1, ruptura: 6, campanha: 3 },
        campanhas_na_janela: [{ inicio: '2026-05-01', fim: '2026-05-03' }],
        unidades_nos_dias_validos: 532,
        demanda_diaria: 6.65,
        desvio_demanda: 2.104,
        minimo_dias_validos: 30,
        pouco_historico: false,
        sem_dados_demanda: false,
      },
      lead_time: {
        fonte: 'sku',
        pedidos_sku: 6,
        pedidos_fornecedor: 20,
        minimo_pedidos_sku: 5,
        lead_times_do_sku_dias: [9, 10, 11],
        lead_time: 10,
        desvio_lead_time: 1.5,
      },
      estoque_seguranca: {
        nivel_servico: 0.98,
        z: 2.0537,
        demanda_diaria: 6.65,
        desvio_demanda: 2.104,
        lead_time: 10,
        desvio_lead_time: 1.5,
        parte_demanda: 44.27,
        parte_lead_time: 99.5,
        estoque_seguranca: 24.62,
      },
      ponto_pedido: {
        demanda_diaria: 6.65,
        lead_time: 10,
        estoque_seguranca: 24.62,
        ponto_pedido: 91.12,
        sem_ponto_porque: null,
      },
    },
    situacao_estoque: {
      estoque_atual: 120,
      capital: 1200,
      unidades_em_aberto: 36,
      pedidos_em_aberto: [],
      posicao: 156,
      ponto_pedido: 91.12,
      no_ponto_de_pedido: false,
      cobertura_dias: 18.05,
      dias_sem_venda: 0,
      ultima_venda: '2026-06-30',
      situacao: 'giro_normal',
      motivo_parado: null,
      decisao: null,
      observacao_decisao: null,
    },
    sugestoes_compra: [],
    periodo_serie: '90d',
    serie_diaria: Array.from({ length: 90 }, (_, i) =>
      dia(i, i < 6 ? { estoque: 0, ruptura: true } : i < 9 ? { campanha: true } : {}),
    ),
    observacao: '',
  }
  mudar(corpo)
  return corpo
}

export const rotaDaFicha = (sku: string) => (url: URL) =>
  url.pathname === `/api/skus/${encodeURIComponent(sku)}`

/** Responde com o período pedido no endereço. */
export const simularFicha = (page: Page, corpo: DetalheSku = ficha()) =>
  page.route(rotaDaFicha(corpo.cadastro.sku), (rota: Route) => {
    const periodo = new URL(rota.request().url()).searchParams.get('periodo')
    return rota.fulfill({
      json: { ...corpo, periodo_serie: periodo === 'historico' ? 'historico' : '90d' },
    })
  })
