// Carregar os dados fictícios. O estado fica fora da função para não se perder ao trocar de tela.
import { ref, shallowRef } from 'vue'
import { comoErroApi, type ErroApi } from '@/api/cliente'
import { carregarDemonstracao } from '@/api/dados'
import { useSituacao } from './useSituacao'

const explorando = ref(false)
const erro = shallowRef<ErroApi | null>(null)

/** Devolve true se a demonstração foi carregada. */
async function explorar(): Promise<boolean> {
  if (explorando.value) return false
  explorando.value = true
  erro.value = null
  try {
    await carregarDemonstracao()
    await useSituacao().atualizar()
    return true
  } catch (falha) {
    erro.value = comoErroApi(falha)
    // Outra aba carregou antes: a tela precisa mostrar o que há agora.
    if (erro.value.codigo === 'dados_ja_carregados') await useSituacao().atualizar()
    return false
  } finally {
    explorando.value = false
  }
}

export function useDemonstracao() {
  return { explorando, erro, explorar }
}
