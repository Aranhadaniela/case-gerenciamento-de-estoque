import type { Situacao } from '@/tipos/api'
import { chamar } from './cliente'

export function buscarSituacao(): Promise<Situacao> {
  return chamar<Situacao>('/api/situacao')
}
