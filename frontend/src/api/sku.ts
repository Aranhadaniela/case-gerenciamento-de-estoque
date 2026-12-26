import type { DetalheSku, SkuResumo } from '@/tipos/api'
import { chamar } from './cliente'

export type Periodo = DetalheSku['periodo_serie']

export function buscarSku(sku: string, periodo: Periodo, signal: AbortSignal): Promise<DetalheSku> {
  return chamar<DetalheSku>(`/api/skus/${encodeURIComponent(sku)}?periodo=${periodo}`, { signal })
}

export const buscarProdutos = () => chamar<SkuResumo[]>('/api/skus')
