// A aba de Compras e quantas linhas (ou produtos, fora do orçamento) cada uma mostra ficam no endereço: voltar da ficha, ou
// recarregar, não perde o lugar.
import { reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { GRUPOS, type Grupo } from './textosDeCompras'

export const POR_VEZ: Record<Grupo, number> = { agora: 50, proximas: 50, fora_do_orcamento: 20 }

export function useAbaNoEndereco() {
  const rota = useRoute()
  const roteador = useRouter()

  const quantas = (valor: unknown, grupo: Grupo) => {
    const n = Number(valor)
    return Number.isInteger(n) && n > POR_VEZ[grupo] ? n : POR_VEZ[grupo]
  }
  const ativa = ref<Grupo>('agora')
  const limites = reactive<Record<Grupo, number>>({ agora: 0, proximas: 0, fora_do_orcamento: 0 })

  // O endereço manda: clicar em "Compras" no menu, já em Compras, volta ao começo.
  const onde = rota.path
  watch(
    () => rota.query,
    (consulta) => {
      if (rota.path !== onde) return // saindo da tela
      ativa.value = GRUPOS.find((g) => g.id === consulta.aba)?.id ?? 'agora'
      for (const { id } of GRUPOS) limites[id] = quantas(consulta[id], id)
    },
    { immediate: true },
  )

  watch([ativa, limites], () => {
    const consulta: Record<string, string> = {}
    if (ativa.value !== 'agora') consulta.aba = ativa.value
    for (const { id } of GRUPOS) {
      if (limites[id] > POR_VEZ[id]) consulta[id] = String(limites[id])
    }
    void roteador.replace({ query: consulta }) // replace: não enche o histórico
  })

  return { ativa, limites }
}
