import type { Simulador } from '@/tipos/api'
import { chamar } from './cliente'

export const buscarSimulador = (signal: AbortSignal) =>
  chamar<Simulador>('/api/simulador', { signal })
