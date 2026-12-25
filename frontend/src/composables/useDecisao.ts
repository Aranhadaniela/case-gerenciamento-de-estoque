// A decisão que está aberta na lista (uma por vez): rascunho, envio e o que deu errado.
import { computed, reactive, ref, shallowRef } from 'vue'
import { comoErroApi, type ErroApi } from '@/api/cliente'
import { salvarDecisao } from '@/api/estoqueParado'
import type { CampoInvalido, DecisaoSalva, ItemParado, StatusDecisao } from '@/tipos/api'

export const MAX_OBSERVACAO = 2000
/** Como o backend conta: um emoji é um caractere, e não dois. */
export const tamanho = (texto: string) => [...texto].length

export function useDecisao() {
  const aberto = shallowRef<ItemParado | null>(null)
  const rascunho = reactive({ status: '' as StatusDecisao | '', observacao: '' })
  const enviando = ref(false)
  const erro = shallowRef<ErroApi | null>(null)
  const faltaOpcao = ref(false)

  const mudou = computed(
    () =>
      aberto.value !== null &&
      (rascunho.status !== '' || rascunho.observacao !== aberto.value.observacao_decisao),
  )
  const longa = computed(() => tamanho(rascunho.observacao) > MAX_OBSERVACAO)

  function abrir(item: ItemParado) {
    aberto.value = item
    // Nenhuma opção marcada: quem decide é a pessoa. A observação já gravada vem junto, senão
    // salvar a apagaria.
    rascunho.status = ''
    rascunho.observacao = item.observacao_decisao
    erro.value = null
    faltaOpcao.value = false
  }

  function fechar() {
    aberto.value = null
    erro.value = null
    faltaOpcao.value = false
  }

  /** O que foi gravado, ou null: faltou preencher, já estava enviando ou a API recusou. */
  async function salvar(): Promise<DecisaoSalva | null> {
    const item = aberto.value
    if (!item || enviando.value) return null
    faltaOpcao.value = rascunho.status === ''
    if (rascunho.status === '' || longa.value) return null
    enviando.value = true
    erro.value = null
    try {
      const salva = await salvarDecisao(item.sku, {
        status: rascunho.status,
        observacao: rascunho.observacao,
      })
      // Se a lista não atualizar, reabrir o item ainda mostra o texto que foi gravado.
      item.observacao_decisao = salva.observacao
      return salva
    } catch (falha) {
      erro.value = comoErroApi(falha)
      return null
    } finally {
      enviando.value = false
    }
  }

  return { aberto, rascunho, enviando, erro, faltaOpcao, mudou, longa, abrir, fechar, salvar }
}

/** A falha ao salvar em uma frase. */
export function textoDaFalha(erro: ErroApi): string {
  if (erro.status === 403) {
    return 'O endereço usado não é aceito. Abra o app por http://localhost:5173.'
  }
  if (erro.codigo === 'nao_encontrado') {
    return 'O servidor ainda não aceita salvar códigos com barra ("/").'
  }
  if (erro.codigo === 'entrada_invalida' && Array.isArray(erro.detalhes)) {
    const nosso = (erro.detalhes as CampoInvalido[]).find((d) => d.motivo.startsWith('Value error, '))
    if (nosso) return `O servidor recusou: ${nosso.motivo.slice('Value error, '.length)}.`
  }
  return erro.message
}
