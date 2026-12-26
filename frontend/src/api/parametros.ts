import type { Parametros, ParametrosResposta } from '@/tipos/api'
import { chamar } from './cliente'

export function buscarParametros(): Promise<ParametrosResposta> {
  return chamar<ParametrosResposta>('/api/parametros')
}

export function salvarParametros(parametros: Parametros): Promise<ParametrosResposta> {
  return chamar<ParametrosResposta>('/api/parametros', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(parametros),
  })
}
