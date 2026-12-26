import type { Rupturas } from '@/tipos/api'
import { chamar } from './cliente'

export const buscarRupturas = (periodo: Rupturas['periodo'], signal: AbortSignal) =>
  chamar<Rupturas>(`/api/rupturas?periodo=${periodo}`, { signal })
