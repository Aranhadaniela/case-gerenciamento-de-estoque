import type { DecisaoEntrada, DecisaoSalva, EstoqueParado } from '@/tipos/api'
import { chamar } from './cliente'

/** O total e o valor ainda sem decisão: o segundo é o total da mesma rota com o filtro da API. */
export async function buscarEstoqueParado(signal: AbortSignal) {
  const [tudo, semDecisao] = await Promise.all([
    chamar<EstoqueParado>('/api/estoque-parado', { signal }),
    chamar<EstoqueParado>('/api/estoque-parado?decisao=para_decidir', { signal }),
  ])
  return { ...tudo, capital_sem_decisao: semDecisao.totais_filtro.capital_dos_skus_parados }
}

export const salvarDecisao = (sku: string, decisao: DecisaoEntrada) =>
  chamar<DecisaoSalva>(`/api/estoque-parado/${encodeURIComponent(sku)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(decisao),
  })
