import type { VisaoGeral } from '@/tipos/api'
import { chamar } from './cliente'

export function buscarVisaoGeral(signal: AbortSignal): Promise<VisaoGeral> {
  return chamar<VisaoGeral>('/api/visao-geral', { signal })
}
