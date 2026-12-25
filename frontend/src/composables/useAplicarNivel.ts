// Gravar um nível de serviço: lê os parâmetros na hora e devolve todos, mudando só nivel_servico.
// Os números vão como vieram, sem passar pelo formulário de texto, que poderia arredondá-los.
import { onUnmounted, ref, shallowRef } from 'vue'
import { comoErroApi, ErroApi } from '@/api/cliente'
import { buscarParametros, salvarParametros } from '@/api/parametros'
import type { NiveisServico, Parametros } from '@/tipos/api'

export interface FalhaAoGravar {
  erro: ErroApi
  /** O pedido de gravar saiu e não houve resposta: não se sabe se o servidor gravou. */
  incerto: boolean
}

export function useAplicarNivel() {
  const enviando = ref(false)
  const falha = shallowRef<FalhaAoGravar | null>(null)
  let vivo = true
  onUnmounted(() => (vivo = false))

  /** true = gravou e a tela continua aberta. */
  async function aplicar(niveis: NiveisServico): Promise<boolean> {
    if (enviando.value) return false
    enviando.value = true
    falha.value = null
    let mandou = false
    try {
      const { definidos, ...atuais } = await buscarParametros()
      // Quem saiu da tela antes do envio desistiu.
      if (!vivo) return false
      // Sem nada gravado não há o que reenviar: mandar campos vazios apagaria o resto.
      if (!definidos) {
        const motivo = 'Os parâmetros não estão mais salvos. Preencha a tela Parâmetros.'
        falha.value = { erro: new ErroApi(409, 'parametros_ausentes', motivo), incerto: false }
        return false
      }
      mandou = true
      await salvarParametros({ ...(atuais as Parametros), nivel_servico: { ...niveis } })
      return vivo
    } catch (e) {
      const erro = comoErroApi(e)
      falha.value = { erro, incerto: mandou && erro.codigo === 'api_desligada' }
      return false
    } finally {
      enviando.value = false
    }
  }

  return { enviando, falha, aplicar }
}
