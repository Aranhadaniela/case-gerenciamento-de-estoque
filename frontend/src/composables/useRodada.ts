// A rodada em andamento é uma só para o app: sair da tela não a interrompe, e quem volta a vê.
import { ref, shallowRef } from 'vue'
import { comoErroApi, type ErroApi } from '@/api/cliente'
import { buscarUltimaRodada, rodarAgente } from '@/api/agente'
import type { RodadaDoAgente } from '@/tipos/api'

export type FalhaDaRodada =
  | { tipo: 'erro'; erro: ErroApi }
  // A conexão caiu. `conferida`: a última rodada foi consultada e ainda é a de antes.
  | { tipo: 'conexao'; conferida: boolean }

const emAndamento = ref(false)
const conferindo = ref(false)
const falha = shallowRef<FalhaDaRodada | null>(null)
const recente = shallowRef<RodadaDoAgente | null>(null)
let anterior: number | null = null

/** O servidor pode ter terminado sem a resposta chegar: a última rodada diz. */
async function conferir() {
  if (conferindo.value) return
  conferindo.value = true
  try {
    const ultima = await buscarUltimaRodada()
    if (ultima && ultima.id !== anterior) {
      falha.value = null
      recente.value = ultima
    } else {
      falha.value = { tipo: 'conexao', conferida: true }
    }
  } catch {
    falha.value = { tipo: 'conexao', conferida: false }
  } finally {
    conferindo.value = false
  }
}

/** `idAnterior`: a rodada que estava na tela antes desta. */
async function preparar(idAnterior: number | null) {
  if (emAndamento.value) return
  emAndamento.value = true
  falha.value = null
  recente.value = null
  anterior = idAnterior
  try {
    recente.value = await rodarAgente()
  } catch (e) {
    const erro = comoErroApi(e)
    if (erro.codigo === 'api_desligada') await conferir()
    else falha.value = { tipo: 'erro', erro }
  } finally {
    emAndamento.value = false
  }
}

/** Ao sair da tela: o que já foi mostrado não volta depois. */
function esquecer() {
  if (emAndamento.value) return
  falha.value = null
  recente.value = null
}

export function useRodada() {
  return { emAndamento, conferindo, falha, recente, preparar, conferir, esquecer }
}
