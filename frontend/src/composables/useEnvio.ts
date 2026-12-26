// Arquivos escolhidos e envio. O estado fica fora da função para não se perder ao trocar de tela.
import { computed, ref, shallowRef } from 'vue'
import { comoErroApi, ErroApi } from '@/api/cliente'
import { ARQUIVOS, enviarDados, type Campo, type Selecao } from '@/api/dados'
import type { ArquivoComErros, CampoInvalido, LimiteDeArquivo } from '@/tipos/api'
import { useSituacao } from './useSituacao'

const selecao = shallowRef<Selecao>({})
const avisos = ref<string[]>([])
const aReescolher = ref<Campo | null>(null)
const enviando = ref(false)
const erro = shallowRef<ErroApi | null>(null)
const relatorio = shallowRef<ArquivoComErros[] | null>(null) // 422 arquivos_invalidos
const substituindo = ref(false)

const completo = computed(() => ARQUIVOS.every(({ campo }) => selecao.value[campo]))

/** Junta os arquivos à seleção, reconhecendo cada um pelo nome. */
function adicionar(arquivos: File[]) {
  if (enviando.value) return
  const nova: Selecao = { ...selecao.value }
  const novosAvisos: string[] = []
  for (const arquivo of arquivos) {
    const nome = arquivo.name.toLowerCase()
    const conhecido = ARQUIVOS.find((a) => a.nome === nome)
    if (!nome.endsWith('.csv')) {
      novosAvisos.push(`“${arquivo.name}” não é um arquivo CSV.`)
    } else if (!conhecido) {
      novosAvisos.push(`“${arquivo.name}” não é um dos 5 arquivos. Use um dos nomes da lista.`)
    } else {
      if (nova[conhecido.campo]) novosAvisos.push(`${conhecido.nome} repetido: ficou o último escolhido.`)
      nova[conhecido.campo] = arquivo
      if (aReescolher.value === conhecido.campo) {
        aReescolher.value = null
        erro.value = null
      }
    }
  }
  selecao.value = nova
  avisos.value = novosAvisos
}

/** Troca o arquivo de um item: só aceita o nome daquele item. */
function trocar(campo: Campo, arquivo: File) {
  const esperado = ARQUIVOS.find((a) => a.campo === campo)!.nome
  if (arquivo.name.toLowerCase() !== esperado) {
    avisos.value = [`Aqui vai ${esperado}. Você escolheu “${arquivo.name}”.`]
    return
  }
  remover(campo)
  adicionar([arquivo])
}

function remover(campo: Campo) {
  const nova = { ...selecao.value }
  delete nova[campo]
  selecao.value = nova
  avisos.value = []
}

function limpar() {
  selecao.value = {}
  avisos.value = []
  aReescolher.value = null
  erro.value = null
  relatorio.value = null
  substituindo.value = false
}

/** Devolve true se os arquivos foram aceitos. */
async function enviar(): Promise<boolean> {
  if (enviando.value || !completo.value) return false
  enviando.value = true
  erro.value = null
  relatorio.value = null
  avisos.value = []
  try {
    await enviarDados(selecao.value)
    await useSituacao().atualizar()
    limpar()
    return true
  } catch (falha) {
    const e = comoErroApi(falha)
    if (e.codigo === 'arquivos_invalidos' && Array.isArray(e.detalhes)) {
      relatorio.value = e.detalhes as ArquivoComErros[]
    } else {
      if (e.codigo === 'arquivo_ilegivel') {
        const { campo } = e.detalhes as { campo: Campo }
        remover(campo)
        aReescolher.value = campo
      }
      erro.value = e
    }
    return false
  } finally {
    enviando.value = false
  }
}

const nomeDoCampo = (campo: string) => ARQUIVOS.find((a) => a.campo === campo)?.nome ?? campo

/** Texto de cada erro de envio. Em todos, os arquivos escolhidos continuam. */
export function mensagemDoEnvio(e: ErroApi): string {
  if (e.codigo === 'envio_em_andamento') return 'Já há um envio em andamento. Aguarde ele terminar.'
  if (e.codigo === 'limite_de_espacos') return 'O app está cheio no momento. Tente de novo mais tarde.'
  if (e.status === 403) {
    return 'O endereço usado não é aceito. Abra o app por http://localhost:5173.'
  }
  if (e.status === 413) {
    const limite = e.detalhes as LimiteDeArquivo | null
    return limite?.arquivo
      ? `O arquivo ${limite.arquivo} passa de ${limite.limite_mb} MB. Nada foi gravado.`
      : 'Os arquivos são grandes demais. Nada foi gravado.'
  }
  if (e.codigo === 'entrada_invalida' && Array.isArray(e.detalhes)) {
    const nomes = (e.detalhes as CampoInvalido[]).map((d) => nomeDoCampo(d.campo))
    return `Falta ou não foi aceito: ${nomes.join(', ')}. Escolha de novo e reenvie.`
  }
  return e.message
}

export function useEnvio() {
  return {
    selecao: selecao,
    avisos: avisos,
    aReescolher: aReescolher,
    enviando: enviando,
    erro: erro,
    relatorio: relatorio,
    substituindo,
    completo,
    adicionar,
    trocar,
    remover,
    limpar,
    enviar,
  }
}
