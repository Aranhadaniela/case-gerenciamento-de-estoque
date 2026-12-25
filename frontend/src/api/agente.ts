import type { MensagemDoPedido, Rascunho, RodadaDoAgente } from '@/tipos/api'
import { chamar } from './cliente'

export const buscarUltimaRodada = (signal?: AbortSignal) =>
  chamar<RodadaDoAgente | null>('/api/agente/rodadas/ultima', { signal })

const enviar = <T>(caminho: string, method: string, corpo: object) =>
  chamar<T>(caminho, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(corpo),
  })

// Sem tempo limite daqui: a rodada pode levar alguns minutos.
export const rodarAgente = () =>
  enviar<RodadaDoAgente>('/api/agente/rodadas', 'POST', { confirmo_envio_ia: true })

export const decidirRascunho = (id: number, status: 'aprovado' | 'descartado') =>
  enviar<Rascunho>(`/api/agente/rascunhos/${id}`, 'PUT', { status })

export const buscarMensagem = (id: number) =>
  chamar<MensagemDoPedido>(`/api/agente/rascunhos/${id}/mensagem`)
