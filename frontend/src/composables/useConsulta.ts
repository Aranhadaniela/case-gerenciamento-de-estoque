// Consulta de uma tela de Decidir: calculando, resposta ou erro. Uma por tela aberta.
import { nextTick, onMounted, onUnmounted, ref, shallowRef, type ShallowRef } from 'vue'
import { useRouter } from 'vue-router'
import { comoErroApi, type ErroApi } from '@/api/cliente'
import { useSituacao } from './useSituacao'

/** 409 que pedem outra tela. */
const DESTINOS: Record<string, string> = {
  dados_nao_carregados: '/arquivos',
  parametros_ausentes: '/parametros',
}

/** `pagina`: o elemento da tela, que precisa ter um h1 com tabindex="-1". */
export function useConsulta<T>(
  buscar: (sinal: AbortSignal) => Promise<T>,
  pagina: Readonly<ShallowRef<HTMLElement | null>>,
) {
  const dados = shallowRef<T | null>(null)
  const erro = shallowRef<ErroApi | null>(null)
  const carregando = ref(false)
  const roteador = useRouter()
  const { atualizar } = useSituacao()
  // Um pedido novo, ou sair da tela, cancela o anterior: resposta atrasada não mexe em nada.
  let pedido: AbortController | null = null
  onUnmounted(() => pedido?.abort())

  async function carregar() {
    pedido?.abort()
    const este = (pedido = new AbortController())
    carregando.value = true
    // Com a tela já preenchida, o erro antigo sai; sem ela, fica até chegar a resposta.
    if (dados.value) erro.value = null
    try {
      const resposta = await buscar(este.signal)
      if (este.signal.aborted) return
      dados.value = resposta
      erro.value = null
    } catch (falha) {
      if (este.signal.aborted) return
      const e = comoErroApi(falha)
      const destino = DESTINOS[e.codigo]
      if (!destino) {
        erro.value = e
        return
      }
      await atualizar()
      if (!este.signal.aborted) await roteador.replace(destino)
    } finally {
      if (pedido === este) carregando.value = false
    }
  }

  onMounted(carregar)

  // O botão fica desligado durante a tentativa e perde o foco: ele volta para um lugar útil.
  async function tentarDeNovo() {
    await carregar()
    await nextTick()
    pagina.value?.querySelector<HTMLElement>(dados.value ? 'h1' : '.aviso button, .aviso a')?.focus()
  }

  return { dados, erro, carregando, carregar, tentarDeNovo }
}
