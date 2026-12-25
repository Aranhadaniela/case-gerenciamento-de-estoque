// A decisão que está aberta na lista (uma por vez): rascunho, envio e o que deu errado.
import { computed, reactive, ref, shallowRef } from 'vue'
import { comoErroApi, type ErroApi } from '@/api/cliente'
import { salvarDecisao } from '@/api/estoqueParado'
import { DECISOES } from './textosDoEstoqueParado'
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

  // O que o formulário mostrou ao abrir: só diferença em relação a isso é texto não salvo.
  const inicial = reactive({ status: '' as StatusDecisao | '', observacao: '' })
  // O que foi salvo aqui, para reabrir certo se a lista não atualizar.
  const gravadas = new Map<string, { status: StatusDecisao; observacao: string }>()

  const mudou = computed(
    () =>
      aberto.value !== null &&
      (rascunho.status !== inicial.status || rascunho.observacao !== inicial.observacao),
  )
  const longa = computed(() => tamanho(rascunho.observacao) > MAX_OBSERVACAO)

  function abrir(item: ItemParado) {
    aberto.value = item
    const { status, observacao } = gravadas.get(item.sku) ?? {
      status: item.decisao,
      observacao: item.observacao_decisao,
    }
    // "Pendente" sem observação é o estado de quem nunca mexeu: nada vem marcado.
    const semDecisao = status === 'pendente' && !observacao
    const conhecida = DECISOES.some((d) => d.id === status)
    inicial.status = semDecisao || !conhecida ? '' : status
    inicial.observacao = observacao
    Object.assign(rascunho, inicial)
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
      gravadas.set(item.sku, salva)
      return salva
    } catch (falha) {
      erro.value = comoErroApi(falha)
      return null
    } finally {
      enviando.value = false
    }
  }

  /** A lista nova já traz o que foi salvo. */
  const esquecerGravadas = () => gravadas.clear()

  return {
    aberto,
    rascunho,
    enviando,
    erro,
    faltaOpcao,
    mudou,
    longa,
    abrir,
    fechar,
    salvar,
    esquecerGravadas,
  }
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
