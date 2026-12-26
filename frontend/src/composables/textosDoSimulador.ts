// As frases e as linhas do Simulador. Os valores são os da API: aqui só há a diferença entre dois deles.
import type { Cenario, NiveisServico, Simulador } from '@/tipos/api'
import { converterPercentual, formatarNumero, formatarReais, SEM_CALCULO } from './formatos'

const CLASSES = ['A', 'B', 'C'] as const

export const porcento = (nivel: number) => `${formatarNumero(converterPercentual(nivel, 'tela'))}%`

export const mesmosNiveis = (x: NiveisServico, y: NiveisServico) =>
  CLASSES.every((c) => x[c] === y[c])

/** "90% para todos" ou "Por classe: A 98%, B 95%, C 90%" */
export function nomeDosNiveis(n: NiveisServico): string {
  if (n.A === n.B && n.B === n.C) return `${porcento(n.A)} para todos`
  return `Por classe: ${CLASSES.map((c) => `${c} ${porcento(n[c])}`).join(', ')}`
}

export interface Linha {
  cenario: Cenario
  nome: string
  emUso: boolean
  recomendado: boolean
  base: boolean // o cenário com que o ganho é comparado
}

/**
 * Os cenários na ordem da API. Um uniforme igual aos níveis em uso é o mesmo cenário: sai da lista
 * e fica só a linha "Em uso".
 */
export function linhasDe(s: Simulador): Linha[] {
  const emUso = s.cenarios.find((c) => c.em_uso)
  const niveisDe = (id: string) => s.cenarios.find((c) => c.id === id)?.niveis
  const melhor = niveisDe(s.maior_ganho_liquido.id)
  const base = niveisDe(s.referencia)
  return s.cenarios
    .filter((c) => c.em_uso || !emUso || !mesmosNiveis(c.niveis, emUso.niveis))
    .map((cenario) => ({
      cenario,
      nome: nomeDosNiveis(cenario.niveis),
      emUso: cenario.em_uso,
      recomendado: !!melhor && mesmosNiveis(cenario.niveis, melhor),
      base: !!base && mesmosNiveis(cenario.niveis, base),
    }))
}

/** Um valor negativo vai em palavras, nunca só com o sinal. */
export function textoDoValor(valor: number | null): string {
  if (valor === null || valor > -0.005) return formatarReais(valor)
  return `${formatarReais(-valor)} a menos`
}

/** null = não dá para calcular; 0 = não muda (sobra de arredondamento conta como zero). */
const sentido = (v: number) => (Math.abs(v) < 0.005 ? 0 : Math.sign(v))

export function textoDoCapital(diferenca: number | null): string {
  if (diferenca === null) return `Quanto muda o capital no estoque de segurança: ${SEM_CALCULO}.`
  if (!sentido(diferenca)) {
    return 'Em relação ao nível em uso, ele pede o mesmo capital no estoque de segurança.'
  }
  const quanto = formatarReais(Math.abs(diferenca))
  const lado = diferenca > 0 ? 'a mais' : 'a menos'
  return `Em relação ao nível em uso, ele pede ${quanto} ${lado} no estoque de segurança.`
}

/** Os dois valores como a API manda: a tela não calcula a diferença. */
export function textoDaMargem(emUso: number | null, recomendado: number | null): string {
  return `Margem perdida estimada por ano: ${formatarReais(emUso)} no nível em uso e ${formatarReais(recomendado)} no recomendado.`
}

export interface LinhaDoEfeito {
  rotulo: string
  atual: string
  novo: string
  diferenca: string
}

/** A diferença vai em palavras: não depende de cor nem de sinal. */
function diferencaEm(atual: number | null, novo: number | null, escrever: (v: number) => string) {
  if (atual === null || novo === null) return SEM_CALCULO
  const d = novo - atual
  if (!sentido(d)) return 'não muda'
  return `${escrever(Math.abs(d))} a ${d > 0 ? 'mais' : 'menos'}`
}

/** O que muda ao trocar o cenário em uso por outro. */
export function efeitoDaTroca(atual: Cenario, novo: Cenario): LinhaDoEfeito[] {
  const linha = (
    rotulo: string,
    valor: (c: Cenario) => number,
    escrever: (v: number) => string = formatarReais,
  ) => ({
    rotulo,
    atual: escrever(valor(atual)),
    novo: escrever(valor(novo)),
    diferenca: diferencaEm(valor(atual), valor(novo), escrever),
  })
  return [
    {
      rotulo: 'Nível de serviço',
      atual: nomeDosNiveis(atual.niveis),
      novo: nomeDosNiveis(novo.niveis),
      diferenca: 'muda o nível',
    },
    linha('Compras dentro do orçamento em 90 dias', (c) => c.compras_90_dias.dentro_do_orcamento),
    linha('Saldo do orçamento', (c) => c.compras_90_dias.saldo),
    linha(
      'Compras fora do orçamento (quantidade)',
      (c) => c.compras_90_dias.sugestoes - c.compras_90_dias.sugestoes_dentro,
      formatarNumero,
    ),
    linha('Capital no estoque de segurança', (c) => c.total.capital),
    linha('Margem perdida estimada por ano', (c) => c.total.margem_perdida_ano),
  ]
}
