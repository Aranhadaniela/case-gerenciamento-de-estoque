// Consulta de uma tela de Decidir: calculando, resposta ou erro. Uma por tela aberta.
import { onMounted, onUnmounted, ref, shallowRef } from 'vue'
import { useRouter } from 'vue-router'
import { comoErroApi, type ErroApi } from '@/api/cliente'
import { useSituacao } from './useSituacao'

/** 409 que pedem outra tela. */
const DESTINOS: Record<string, string> = {
  dados_nao_carregados: '/arquivos',
  parametros_ausentes: '/parametros',
}

export function useConsulta<T>(buscar: (sinal: AbortSignal) => Promise<T>) {
  const dados = shallowRef<T | null>(null)
  const erro = shallowRef<ErroApi | null>(null)
  const carregando = ref(false)
  const roteador = useRouter()
  const { atualizar } = useSituacao()
  // Quem sai da tela cancela o pedido: a resposta atrasada não mexe em mais nada.
  const saida = new AbortController()
  onUnmounted(() => saida.abort())

  async function carregar() {
    if (carregando.value) return
    carregando.value = true
    try {
      const resposta = await buscar(saida.signal)
      if (saida.signal.aborted) return
      dados.value = resposta
      erro.value = null
    } catch (falha) {
      if (saida.signal.aborted) return
      const e = comoErroApi(falha)
      const destino = DESTINOS[e.codigo]
      if (!destino) {
        erro.value = e
        return
      }
      await atualizar()
      if (!saida.signal.aborted) await roteador.replace(destino)
    } finally {
      carregando.value = false
    }
  }

  onMounted(carregar)

  return { dados, erro, carregando, carregar }
}
