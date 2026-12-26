// Ruptura: itens fictícios e a API simulada. Os tipos acusam se o formato mudar.
import type { Page, Route } from '@playwright/test'
import type { ItemRuptura, Rupturas } from '../../src/tipos/api'

export const falta = (mudancas: Partial<ItemRuptura> = {}): ItemRuptura => ({
  sku: 'SKU-001',
  descricao: 'Produto fictício',
  categoria: 'Categoria',
  fornecedor: 'F01',
  classe: 'A',
  dias_ruptura: 6,
  dias_sem_estimativa: 0,
  dias_em_campanha: 0,
  unidades_perdidas: 24.6,
  receita_perdida: 1230,
  margem_perdida: 492,
  margem_unitaria_negativa: false,
  ...mudancas,
})

/** Os totais são inventados de propósito: a tela não pode somar por conta própria. */
export function rupturas(
  itens: ItemRuptura[] = [falta()],
  mudar: (r: Rupturas) => void = () => {},
  periodo: Rupturas['periodo'] = '90d',
): Rupturas {
  const totais = {
    skus: itens.length,
    dias_ruptura: itens.length ? 37 : 0,
    dias_sem_estimativa: 0,
    dias_em_campanha: 0,
    unidades_perdidas: 1,
    receita_perdida: itens.length ? (periodo === '90d' ? 5555.55 : 7777.77) : 0,
    margem_perdida: itens.length ? 2222.22 : 0,
  }
  const corpo: Rupturas = {
    data_referencia: '2026-06-30',
    periodo,
    totais,
    totais_filtro: structuredClone(totais),
    itens,
    observacao: '',
  }
  mudar(corpo)
  return corpo
}

export const ROTA_RUPTURAS = (url: URL) => url.pathname === '/api/rupturas'
export const periodoPedido = (rota: Route) =>
  new URL(rota.request().url()).searchParams.get('periodo') as Rupturas['periodo']

/** Responde com o período pedido e devolve os períodos consultados. */
export async function simularRupturas(
  page: Page,
  itens: ItemRuptura[] = [falta()],
  mudar: (r: Rupturas) => void = () => {},
) {
  const pedidos: string[] = []
  await page.route(ROTA_RUPTURAS, (rota) => {
    pedidos.push(periodoPedido(rota))
    return rota.fulfill({ json: rupturas(itens, mudar, periodoPedido(rota)) })
  })
  return pedidos
}
