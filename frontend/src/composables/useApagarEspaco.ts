import { ref } from 'vue'
import { comoErroApi } from '@/api/cliente'
import { apagarEspaco } from '@/api/espaco'

export function useApagarEspaco() {
  const apagando = ref(false)
  const mensagemDeErro = ref('')

  /** Devolve true se os dados foram apagados. Quem chama atualiza a situação. */
  async function apagar(): Promise<boolean> {
    if (apagando.value) return false
    apagando.value = true
    mensagemDeErro.value = ''
    try {
      await apagarEspaco()
      return true
    } catch (falha) {
      const e = comoErroApi(falha)
      if (e.status === 409) {
        mensagemDeErro.value = 'Há um envio ou uma rodada em andamento. Tente apagar de novo daqui a pouco.'
      } else if (e.status === 403) {
        mensagemDeErro.value = 'O endereço usado não é aceito. Abra o app por http://localhost:5173.'
      } else {
        mensagemDeErro.value = e.message
      }
      return false
    } finally {
      apagando.value = false
    }
  }

  return { apagando, mensagemDeErro, apagar }
}
