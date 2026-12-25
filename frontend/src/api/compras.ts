import type { ComprasSugeridas } from '@/tipos/api'
import { baixar, chamar } from './cliente'

export function buscarCompras(signal: AbortSignal): Promise<ComprasSugeridas> {
  return chamar<ComprasSugeridas>('/api/compras-sugeridas', { signal })
}

export function baixarPlanilha(signal: AbortSignal) {
  return baixar('/api/compras-sugeridas/planilha', 'plano_de_compras.xlsx', { signal })
}
