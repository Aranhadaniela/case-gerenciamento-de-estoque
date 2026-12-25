// A aba aberta e quantos itens cada uma mostra ficam no endereço: voltar da ficha, ou recarregar,
// não perde o lugar.
import { reactive, ref, watch, type Ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { Grupo } from './textosDeCompras'

export const POR_VEZ: Record<Grupo, number> = { agora: 50, proximas: 50, fora_do_orcamento: 20 }

/**
 * `porVez`: quantos itens cada aba mostra de cada vez. A primeira chave é a inicial.
 * `nome`: o parâmetro do endereço que guarda a escolhida.
 */
export function useAbaNoEndereco<T extends string>(porVez: Record<T, number>, nome = 'aba') {
  const rota = useRoute()
  const roteador = useRouter()
  const ids = Object.keys(porVez) as T[]
  const inicial = ids[0]!

  const quantas = (valor: unknown, aba: T) => {
    const n = Number(valor)
    return Number.isInteger(n) && n > porVez[aba] ? n : porVez[aba]
  }
  const ativa = ref(inicial) as Ref<T>
  const limites = reactive({ ...porVez }) as Record<T, number>

  // O endereço manda: clicar no item do menu, já na tela, volta ao começo.
  const onde = rota.path
  watch(
    () => rota.query,
    (consulta) => {
      if (rota.path !== onde) return // saindo da tela
      ativa.value = ids.find((id) => id === consulta[nome]) ?? inicial
      for (const id of ids) limites[id] = quantas(consulta[id], id)
    },
    { immediate: true },
  )

  watch([ativa, limites], () => {
    const consulta: Record<string, string> = {}
    if (ativa.value !== inicial) consulta[nome] = ativa.value
    for (const id of ids) {
      if (limites[id] > porVez[id]) consulta[id] = String(limites[id])
    }
    void roteador.replace({ query: consulta }) // replace: não enche o histórico
  })

  return { ativa, limites }
}
