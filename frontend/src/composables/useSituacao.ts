// A situação é uma só para o app inteiro: o estado fica fora da função.
import { ref, shallowRef } from 'vue'
import { comoErroApi, type ErroApi } from '@/api/cliente'
import { buscarSituacao } from '@/api/situacao'
import type { Situacao } from '@/tipos/api'

const situacao = shallowRef<Situacao | null>(null)
const erro = shallowRef<ErroApi | null>(null)
const carregando = ref(false)
let emAndamento: Promise<void> | null = null
let ultimoPedido = 0

/** Consulta de novo. Se houver duas consultas juntas, vale a mais nova. */
function atualizar(): Promise<void> {
  const pedido = ++ultimoPedido
  carregando.value = true
  const consulta = (async () => {
    try {
      const resposta = await buscarSituacao()
      if (pedido !== ultimoPedido) return
      situacao.value = resposta
      erro.value = null
    } catch (falha) {
      if (pedido !== ultimoPedido) return
      // Sem resposta não se sabe nada: não é o mesmo que "não há dados".
      situacao.value = null
      erro.value = comoErroApi(falha)
    } finally {
      if (pedido === ultimoPedido) {
        carregando.value = false
        emAndamento = null
      }
    }
  })()
  emAndamento = consulta
  return consulta
}

/** Consulta só se ainda não houver resposta, reaproveitando a que já saiu. */
function garantir(): Promise<void> {
  if (situacao.value) return Promise.resolve()
  return emAndamento ?? atualizar()
}

export function useSituacao() {
  return {
    situacao: situacao,
    erro: erro,
    carregando: carregando,
    atualizar,
    garantir,
  }
}
