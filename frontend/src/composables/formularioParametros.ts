// O formulário guarda TEXTO (o que a pessoa digitou). Aqui ficam as regras de cada campo e a
// ida e volta para o formato da API. Os limites são os de backend/app/esquemas/parametros.py e
// das colunas em backend/app/modelos/tabelas.py. Quem decide de verdade é o backend.
import type { Parametros, ParametrosResposta } from '@/tipos/api'
import { converterPercentual, formatarNumero, lerNumero } from './formatos'

interface Regra {
  rotulo: string
  unidade: string
  tipo: 'dinheiro' | 'percentual' | 'dias'
  min: number
  max: number
  ajuda?: string
}

const percentual = { unidade: '%', tipo: 'percentual', min: 0, max: 100 } as const
const nivel = { unidade: '%', tipo: 'percentual', min: 50, max: 99.9 } as const
const dias = { unidade: 'dias', tipo: 'dias', min: 1, max: 2147483647 } as const

// As chaves são os nomes que a API usa nos erros 422.
export const REGRAS = {
  orcamento_90_dias: {
    rotulo: 'Orçamento de 90 dias',
    unidade: 'R$',
    tipo: 'dinheiro',
    min: 0.01,
    max: 9999999999.99,
  },
  custo_capital_ano: { rotulo: 'Custo de capital', ...percentual, unidade: '% ao ano' },
  custo_armazenagem_mes: { rotulo: 'Armazenagem', ...percentual, unidade: '% ao mês' },
  desconto_maximo: { rotulo: 'Desconto máximo', ...percentual },
  'nivel_servico.A': { rotulo: 'Classe A', ...nivel },
  'nivel_servico.B': { rotulo: 'Classe B', ...nivel },
  'nivel_servico.C': { rotulo: 'Classe C', ...nivel },
  limite_cobertura_dias: {
    rotulo: 'Limite de cobertura',
    ...dias,
    ajuda: 'Estoque que dura mais que isso é tratado como parado.',
  },
  periodo_revisao_dias: {
    rotulo: 'Período de revisão',
    ...dias,
    ajuda: 'De quantos em quantos dias as compras são revistas.',
  },
} satisfies Record<string, Regra>

export type Campo = keyof typeof REGRAS
export const CAMPOS = Object.keys(REGRAS) as Campo[]

export interface CampanhaDigitada {
  id: number // só da tela, para a lista do Vue e para ligar os erros
  nome: string
  inicio: string // AAAA-MM-DD, como o <input type="date"> entrega: nunca vira Date
  fim: string
}

export interface Formulario {
  valores: Record<Campo, string>
  campanhas: CampanhaDigitada[]
}

let proximoId = 0
export const novaCampanha = (nome = '', inicio = '', fim = ''): CampanhaDigitada => ({
  id: ++proximoId,
  nome,
  inicio,
  fim,
})

export const chaveCampanha = (id: number, campo: 'nome' | 'inicio' | 'fim') =>
  `campanha.${id}.${campo}`

function paraTexto(valor: number | null | undefined, tipo: Regra['tipo']): string {
  if (valor === null || valor === undefined) return ''
  if (tipo === 'percentual') return formatarNumero(converterPercentual(valor, 'tela'))
  if (tipo === 'dias') return formatarNumero(valor)
  return valor.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

/** Sem nada gravado (definidos: false), tudo fica vazio. Não há valor padrão. */
export function daApi(resposta: ParametrosResposta): Formulario {
  const valores = {} as Record<Campo, string>
  for (const campo of CAMPOS) {
    const valor =
      campo === 'nivel_servico.A' || campo === 'nivel_servico.B' || campo === 'nivel_servico.C'
        ? resposta.nivel_servico?.[campo.slice(-1) as 'A' | 'B' | 'C']
        : resposta[campo]
    valores[campo] = paraTexto(valor, REGRAS[campo].tipo)
  }
  return {
    valores,
    campanhas: (resposta.campanhas ?? []).map((c) => novaCampanha(c.nome, c.inicio, c.fim)),
  }
}

function erroDoNumero(texto: string, regra: Regra): string {
  if (!texto.trim()) return 'Preencha este campo.'
  const numero = lerNumero(texto)
  if (numero === null) {
    return texto.includes('.')
      ? 'Use vírgula para as casas decimais. O ponto só separa milhar, como em 1.234,56.'
      : 'Digite um número, como 1.234,56.'
  }
  if (regra.tipo === 'dias' && !Number.isInteger(numero)) return 'Use um número inteiro de dias.'
  if (/,\d{3}/.test(texto)) return 'Use no máximo duas casas decimais.'
  if (numero < regra.min || numero > regra.max) {
    if (regra.tipo === 'percentual') {
      return `Use um valor de ${formatarNumero(regra.min)} a ${formatarNumero(regra.max)}.`
    }
    return numero < regra.min ? 'Use um valor maior que zero.' : 'Número grande demais.'
  }
  return ''
}

const DATA = /^\d{4}-\d{2}-\d{2}$/

/** Só os campos com problema. */
export function validar({ valores, campanhas }: Formulario): Record<string, string> {
  const erros: Record<string, string> = {}
  for (const campo of CAMPOS) {
    const erro = erroDoNumero(valores[campo], REGRAS[campo])
    if (erro) erros[campo] = erro
  }
  for (const c of campanhas) {
    if (!c.nome.trim()) erros[chaveCampanha(c.id, 'nome')] = 'Preencha o nome.'
    if (!DATA.test(c.inicio)) erros[chaveCampanha(c.id, 'inicio')] = 'Informe a data de início.'
    if (!DATA.test(c.fim)) erros[chaveCampanha(c.id, 'fim')] = 'Informe a data de fim.'
    else if (DATA.test(c.inicio) && c.fim <= c.inicio) {
      // Texto AAAA-MM-DD se compara direto. O backend também recusa o mesmo dia.
      erros[chaveCampanha(c.id, 'fim')] = 'O fim precisa ser depois do início.'
    }
  }
  return erros
}

/** Só chame com o formulário sem erros: campo vazio nunca pode virar zero. */
export function paraApi({ valores, campanhas }: Formulario): Parametros {
  const numero = (campo: Campo) => {
    const lido = lerNumero(valores[campo])
    if (lido === null) throw new Error(`Campo sem número: ${campo}`)
    return REGRAS[campo].tipo === 'percentual' ? converterPercentual(lido, 'api') : lido
  }
  return {
    orcamento_90_dias: numero('orcamento_90_dias'),
    custo_capital_ano: numero('custo_capital_ano'),
    custo_armazenagem_mes: numero('custo_armazenagem_mes'),
    desconto_maximo: numero('desconto_maximo'),
    nivel_servico: {
      A: numero('nivel_servico.A'),
      B: numero('nivel_servico.B'),
      C: numero('nivel_servico.C'),
    },
    limite_cobertura_dias: numero('limite_cobertura_dias'),
    periodo_revisao_dias: numero('periodo_revisao_dias'),
    campanhas: campanhas.map(({ nome, inicio, fim }) => ({ nome: nome.trim(), inicio, fim })),
  }
}
