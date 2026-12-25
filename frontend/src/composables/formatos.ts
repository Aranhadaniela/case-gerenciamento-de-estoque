/** "2026-06-30" -> "30/06/2026", sem passar por Date (que mudaria o dia conforme o fuso). */
export function formatarData(data: string): string {
  return data.split('-').reverse().join('/')
}

/** Data e hora no horário local de quem está vendo. */
export function formatarDataHora(instante: string): string {
  return new Date(instante).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
}

export function formatarNumero(valor: number): string {
  return valor.toLocaleString('pt-BR')
}

/**
 * A API usa fração (0,125) e a tela usa porcentagem (12,5). É o único lugar que converte.
 * O backend guarda quatro casas na fração (duas na porcentagem), e o arredondamento
 * também evita sobras como 7,000000000000001.
 */
export function converterPercentual(valor: number, para: 'api' | 'tela'): number {
  return para === 'api' ? Math.round(valor * 100) / 10000 : Math.round(valor * 10000) / 100
}

// Ponto só como separador de milhar correto: 1.234,56 sim; 1.5 e 0.500 não.
const NUMERO_BR = /^-?(\d+|[1-9]\d{0,2}(\.\d{3})+)(,\d+)?$/

/** null = não é um número no formato brasileiro (campo vazio é tratado por quem chama). */
export function lerNumero(texto: string): number | null {
  const limpo = texto.trim()
  return NUMERO_BR.test(limpo) ? Number(limpo.replaceAll('.', '').replace(',', '.')) : null
}

export const SEM_CALCULO = 'não foi possível calcular'

/** A API manda null quando a conta não dá um número. Sobra de arredondamento vira zero, sem "-R$ 0,00". */
const semSobra = (valor: number) => (Math.abs(valor) < 0.005 ? 0 : valor)

/** 97712.4 -> "R$ 97.712,40" */
export function formatarReais(valor: number | null): string {
  if (valor === null) return SEM_CALCULO
  return semSobra(valor).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
}

/** 97712.4 -> "R$ 97,7 mil". Abaixo de mil não há o que abreviar. */
export function formatarReaisAbreviado(valor: number | null): string {
  if (valor === null || Math.abs(valor) < 1000) return formatarReais(valor)
  return valor.toLocaleString('pt-BR', {
    style: 'currency',
    currency: 'BRL',
    notation: 'compact',
    minimumFractionDigits: 0,
    maximumFractionDigits: 1,
  })
}

/** Parte de um todo maior que zero. Não arredonda uma parte pequena para 0% nem uma quase inteira para 100%. */
export function formatarParte(parte: number, todo: number): string {
  const porcento = (semSobra(parte) / todo) * 100
  if (porcento > 0 && porcento < 1) return 'menos de 1%'
  if (porcento > 99 && porcento < 100) return 'mais de 99%'
  return `${Math.round(porcento)}%`
}

/** Até duas casas. Um valor pequeno não vira "0". */
export function formatarDecimal(valor: number | null): string {
  if (valor === null) return SEM_CALCULO
  if (valor > 0 && valor < 0.01) return 'menos de 0,01'
  return valor.toLocaleString('pt-BR', { maximumFractionDigits: 2 })
}
