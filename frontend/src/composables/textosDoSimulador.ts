// As frases e as linhas do Simulador. Nenhum valor é somado ou recalculado aqui.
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

export function textoDaMargem(diferenca: number | null): string {
  if (diferenca === null) return `Quanto muda a margem perdida em 90 dias: ${SEM_CALCULO}.`
  if (!sentido(diferenca)) return 'A margem perdida estimada em 90 dias não muda.'
  const verbo = diferenca > 0 ? 'sobe' : 'cai'
  return `A margem perdida estimada em 90 dias ${verbo} ${formatarReais(Math.abs(diferenca))}.`
}
