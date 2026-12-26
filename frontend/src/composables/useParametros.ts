// Estado da tela Parâmetros: carregar, validar, salvar. Um por tela aberta (nada é compartilhado).
import { computed, reactive, ref, shallowRef } from 'vue'
import { comoErroApi, type ErroApi } from '@/api/cliente'
import { buscarParametros, salvarParametros } from '@/api/parametros'
import type { CampoInvalido } from '@/tipos/api'
import {
  CAMPOS,
  chaveCampanha,
  daApi,
  ERRO_DA_LISTA,
  novaCampanha,
  paraApi,
  validar,
  type Campo,
  type Formulario,
} from './formularioParametros'
import { useSituacao } from './useSituacao'

const retrato = ({ valores, campanhas }: Formulario) =>
  JSON.stringify([valores, campanhas.map((c) => [c.nome, c.inicio, c.fim])])

export function useParametros() {
  const formulario = ref<Formulario | null>(null) // null = ainda não consultado: não há formulário
  const erroDeCarga = shallowRef<ErroApi | null>(null)
  const carregando = ref(false)
  const salvando = ref(false)
  const salvo = ref(false)
  const gravado = ref('') // retrato do que está no servidor, para saber se há mudança

  const visiveis = reactive(new Set<string>()) // erros do navegador que já podem aparecer
  const doServidor = ref<Record<string, string>>({}) // erros 422 ligados a um campo
  const errosNoTopo = ref<string[]>([])
  const erroAoSalvar = shallowRef<ErroApi | null>(null)

  const locais = computed(() => (formulario.value ? validar(formulario.value) : {}))
  const mudou = computed(
    () => formulario.value !== null && retrato(formulario.value) !== gravado.value,
  )
  const erroDe = (chave: string): string =>
    // O da lista aparece na hora: não há um campo de onde "sair".
    (visiveis.has(chave) || chave === ERRO_DA_LISTA ? locais.value[chave] : '') ||
    doServidor.value[chave] ||
    ''

  function receber(novo: Formulario) {
    formulario.value = novo
    gravado.value = retrato(novo)
    visiveis.clear()
    doServidor.value = {}
  }

  async function carregar() {
    carregando.value = true
    erroDeCarga.value = null
    try {
      const resposta = await buscarParametros()
      receber(daApi(resposta))
      // Valor gravado antes de um limite existir: o erro já aparece, para ser corrigido.
      if (resposta.definidos) Object.keys(locais.value).forEach((chave) => visiveis.add(chave))
    } catch (falha) {
      erroDeCarga.value = comoErroApi(falha)
    } finally {
      carregando.value = false
    }
  }

  /** Enquanto a pessoa digita, o erro do campo some. */
  function aoDigitar(chave: string) {
    visiveis.delete(chave)
    delete doServidor.value[chave]
    salvo.value = false
  }

  const aoSair = (chave: string) => visiveis.add(chave)

  function adicionarCampanha() {
    formulario.value?.campanhas.push(novaCampanha())
    salvo.value = false
  }

  function removerCampanha(id: number) {
    if (!formulario.value) return
    formulario.value.campanhas = formulario.value.campanhas.filter((c) => c.id !== id)
    delete doServidor.value[ERRO_DA_LISTA]
    salvo.value = false
  }

  /** Liga cada erro 422 ao seu campo. O que não der vai para o topo. */
  function distribuir(detalhes: CampoInvalido[]) {
    for (const { campo, motivo } of detalhes) {
      // Mensagens nossas do backend vêm em português; as do Pydantic, em inglês.
      const texto = motivo.startsWith('Value error, ')
        ? `O servidor recusou: ${motivo.slice('Value error, '.length)}.`
        : 'O servidor não aceitou este valor.'
      // "campanhas.0.fim", ou "campanhas.0" quando o problema é das datas juntas.
      const [, posicao, parte] = /^campanhas\.(\d+)(?:\.(nome|inicio|fim))?$/.exec(campo) ?? []
      const campanha = posicao ? formulario.value?.campanhas[Number(posicao)] : undefined
      if (campanha) {
        const qual = (parte ?? 'fim') as 'nome' | 'inicio' | 'fim'
        doServidor.value[chaveCampanha(campanha.id, qual)] = texto
      } else if (CAMPOS.includes(campo as Campo)) {
        doServidor.value[campo] = texto
      } else {
        errosNoTopo.value.push(`${campo || 'Formulário'}: ${texto}`)
      }
    }
  }

  /** 'salvo', 'invalido' (há campo a corrigir), 'falhou' ou 'ignorado' (já estava salvando). */
  async function salvar(): Promise<'salvo' | 'invalido' | 'falhou' | 'ignorado'> {
    if (salvando.value || !formulario.value) return 'ignorado'
    erroAoSalvar.value = null
    errosNoTopo.value = []
    doServidor.value = {}
    salvo.value = false
    Object.keys(locais.value).forEach((chave) => visiveis.add(chave))
    if (Object.keys(locais.value).length) return 'invalido'

    salvando.value = true
    try {
      receber(daApi(await salvarParametros(paraApi(formulario.value))))
      await useSituacao().atualizar() // libera o menu
      salvo.value = true
      return 'salvo'
    } catch (falha) {
      const erro = comoErroApi(falha)
      if (erro.codigo === 'entrada_invalida' && Array.isArray(erro.detalhes)) {
        distribuir(erro.detalhes as CampoInvalido[])
        return Object.keys(doServidor.value).length ? 'invalido' : 'falhou'
      }
      erroAoSalvar.value = erro
      return 'falhou'
    } finally {
      salvando.value = false
    }
  }

  return {
    formulario,
    erroDeCarga,
    carregando,
    salvando,
    salvo,
    mudou,
    erroAoSalvar,
    errosNoTopo,
    erroDe,
    carregar,
    aoDigitar,
    aoSair,
    adicionarCampanha,
    removerCampanha,
    salvar,
  }
}
