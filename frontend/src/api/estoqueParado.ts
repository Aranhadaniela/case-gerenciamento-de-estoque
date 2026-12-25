import type { DecisaoEntrada, DecisaoSalva, EstoqueParado } from '@/tipos/api'
import { chamar } from './cliente'

export const buscarEstoqueParado = (signal: AbortSignal) =>
  chamar<EstoqueParado>('/api/estoque-parado', { signal })

export const salvarDecisao = (sku: string, decisao: DecisaoEntrada) =>
  chamar<DecisaoSalva>(`/api/estoque-parado/${encodeURIComponent(sku)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(decisao),
  })
