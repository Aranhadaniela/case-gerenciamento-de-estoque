// Simulador: cenários fictícios e a API simulada. Os tipos acusam se o formato mudar.
import type { Page } from '@playwright/test'
import type { Cenario, NiveisServico, Simulador } from '../../src/tipos/api'

export const todos = (n: number): NiveisServico => ({ A: n, B: n, C: n })
export const POR_CLASSE: NiveisServico = { A: 0.98, B: 0.95, C: 0.9 }

export function cenario(
  id: string,
  niveis: NiveisServico,
  total: Partial<Cenario['total']> = {},
): Cenario {
  const metricas: Cenario['total'] = {
    capital: 1000,
    custo_anual: 240,
    falta_por_ciclo: 1,
    margem_perdida_ano: 5000,
    margem_perdida_90d: 1232.88,
    skus: 30,
    margem_protegida: 0,
    custo_extra: 0,
    ganho_liquido: 0,
    ganho_vs_anterior: null,
    diferenca_vs_em_uso: { capital: 0, margem_perdida_90d: 0 },
    ...total,
  }
  return {
    id,
    tipo: id === 'por_classe' ? 'por_classe' : 'uniforme',
    niveis,
    em_uso: id === 'por_classe',
    total: metricas,
    por_classe: { A: metricas, B: metricas, C: metricas },
    compras_90_dias: {
      orcamento: 1,
      necessidade_total: 1,
      dentro_do_orcamento: 1,
      fora_do_orcamento: 0,
      saldo: 0,
      sugestoes: 1,
      sugestoes_dentro: 1,
    },
  }
}

const linha = (
  id: string,
  niveis: NiveisServico,
  [capital, custo, margem, ganho]: [number, number, number, number],
  [dCapital, dMargem]: [number, number] = [0, 0],
) =>
  cenario(id, niveis, {
    capital,
    custo_anual: custo,
    margem_perdida_ano: margem,
    ganho_liquido: ganho,
    diferenca_vs_em_uso: { capital: dCapital, margem_perdida_90d: dMargem },
  })

/** Os valores são inventados e não batem entre si: a tela não pode fazer contas. */
export function simulacao(mudar: (s: Simulador) => void = () => {}): Simulador {
  const corpo: Simulador = {
    data_referencia: '2026-06-30',
    skus_avaliados: 30,
    referencia: 'uniforme_0.9',
    em_uso: 'por_classe',
    parametros: {
      custo_capital_ano: 0.12,
      custo_armazenagem_mes: 0.01,
      periodo_revisao_dias: 14,
      orcamento_90_dias: 250000,
    },
    cenarios: [
      linha('uniforme_0.9', todos(0.9), [1000, 240, 9000, 0], [-500, 800]),
      linha('uniforme_0.95', todos(0.95), [1300, 312, 6000, 2900], [-200, 300]),
      linha('por_classe', POR_CLASSE, [1500, 360, 5000, 3800]),
      linha('uniforme_0.98', todos(0.98), [1900, 456, 3000, 5700], [12000, -450]),
      linha('uniforme_0.99', todos(0.99), [2600, 624, 2000, -150], [25000, -700]),
    ],
    maior_ganho_liquido: { id: 'uniforme_0.98', ganho_liquido: 5700, capital: 1900 },
    avisos: [],
    premissas: [
      { codigo: 'distribuicao_normal', mensagem: 'Premissa um.' },
      { codigo: 'margem_perdida_e_estimativa', mensagem: 'Premissa dois.' },
    ],
    observacao: 'Observação da API.',
  }
  mudar(corpo)
  return corpo
}

export const ROTA_SIMULADOR = (url: URL) => url.pathname === '/api/simulador'

/** Devolve quantas vezes a simulação foi pedida. */
export async function simularSimulador(page: Page, corpo: () => Simulador = () => simulacao()) {
  const pedidos: number[] = []
  await page.route(ROTA_SIMULADOR, (rota) => {
    pedidos.push(pedidos.length + 1)
    return rota.fulfill({ json: corpo() })
  })
  return pedidos
}
