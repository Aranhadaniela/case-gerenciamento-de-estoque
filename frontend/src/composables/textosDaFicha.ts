// Os códigos da ficha em texto simples. Um código novo nunca quebra a tela.
const PARADO: Record<string, string> = {
  descontinuado_com_estoque: 'Foi descontinuado e ainda tem estoque.',
  sem_venda_90_dias: 'Não vende há 90 dias ou mais.',
  cobertura_acima_do_limite: 'O estoque dura mais que o limite que você definiu.',
}
export const textoDoParado = (motivo: string | null) =>
  PARADO[motivo ?? ''] ?? 'Motivo que esta tela ainda não conhece.'

const DECISAO: Record<string, string> = {
  pendente: 'pendente',
  em_analise: 'em análise',
  decidido: 'decidido',
}
export const textoDaDecisao = (decisao: string | null) =>
  DECISAO[decisao ?? ''] ?? 'situação que esta tela ainda não conhece'

/** As sugestões do produto, da data limite mais próxima para a mais distante. */
export const porData = <T extends { data_limite: string }>(sugestoes: T[]): T[] =>
  [...sugestoes].sort((a, b) => (a.data_limite < b.data_limite ? -1 : a.data_limite > b.data_limite ? 1 : 0))
