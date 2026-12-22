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
