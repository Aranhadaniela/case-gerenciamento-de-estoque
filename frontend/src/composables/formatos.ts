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
