import { onUnmounted, ref } from 'vue'
import { comoErroApi } from '@/api/cliente'
import { baixarPlanilha } from '@/api/compras'

/** Entrega o conteúdo ao navegador como download. */
function salvarArquivo(conteudo: Blob, nome: string) {
  const endereco = URL.createObjectURL(conteudo)
  const link = document.createElement('a')
  link.href = endereco
  link.download = nome
  link.click()
  // Com folga: alguns navegadores só leem o endereço depois do clique.
  setTimeout(() => URL.revokeObjectURL(endereco), 1000)
}

export function useBaixarPlanilha() {
  const baixando = ref(false)
  const mensagemDeErro = ref('')
  const saida = new AbortController()
  onUnmounted(() => saida.abort())

  async function baixar() {
    if (baixando.value) return
    baixando.value = true
    mensagemDeErro.value = ''
    try {
      const { conteudo, nome } = await baixarPlanilha(saida.signal)
      if (!saida.signal.aborted) salvarArquivo(conteudo, nome)
    } catch (falha) {
      if (!saida.signal.aborted) mensagemDeErro.value = comoErroApi(falha).message
    } finally {
      baixando.value = false
    }
  }

  return { baixando, mensagemDeErro, baixar }
}
