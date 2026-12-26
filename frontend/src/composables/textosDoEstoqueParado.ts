// Os códigos da tela Estoque parado em texto. Um código desconhecido aparece como veio.
import type { ItemParado, StatusDecisao } from '@/tipos/api'
import { formatarData, formatarNumero, formatarReais } from './formatos'

export type Aba = 'para_decidir' | 'decididos'
export const NOME_DA_ABA: Record<Aba, string> = {
  para_decidir: 'Para decidir',
  decididos: 'Decididos',
}
export const abaDaDecisao = (decisao: string): Aba =>
  decisao === 'decidido' ? 'decididos' : 'para_decidir'

const texto = (mapa: Record<string, string>, codigo: string) => mapa[codigo] ?? codigo

const MOTIVOS: Record<string, string> = {
  descontinuado_com_estoque: 'Descontinuado com estoque',
  sem_venda_90_dias: 'Sem venda há 90 dias ou mais',
  cobertura_acima_do_limite: 'Estoque para muitos dias',
}
export function textoDoMotivoParado(motivo: string, cobertura: number | null): string {
  const base = texto(MOTIVOS, motivo)
  if (motivo !== 'cobertura_acima_do_limite' || cobertura === null) return base
  const dias = Math.round(cobertura)
  return `${base} (${formatarNumero(dias)} ${dias === 1 ? 'dia' : 'dias'})`
}

export const textoDaAcao = (acao: string) =>
  texto(
    {
      liquidar: 'Liquidar',
      pausar_compras_e_avaliar_promocao: 'Pausar compras e avaliar promoção',
    },
    acao,
  )

export const DECISOES: { id: StatusDecisao; nome: string }[] = [
  { id: 'pendente', nome: 'Pendente' },
  { id: 'em_analise', nome: 'Em análise' },
  { id: 'decidido', nome: 'Decidido' },
]
/** O que cada opção quer dizer, e onde o produto fica. */
export const O_QUE_E: Record<StatusDecisao, string> = {
  pendente: 'Ainda não analisei. Fica em “Para decidir”.',
  em_analise: 'Estou avaliando. Fica em “Para decidir”.',
  decidido: 'Já sei o que fazer. Vai para “Decididos”.',
}
export const textoDaSituacao = (decisao: string) =>
  DECISOES.find((d) => d.id === decisao)?.nome ?? decisao

const NAO_AVALIADO: Record<string, string> = {
  sem_demanda_conhecida: 'Sem demanda conhecida',
  demanda_zero: 'Demanda zero',
}
export const textoNaoAvaliado = (motivo: string) => texto(NAO_AVALIADO, motivo)

export function textoDaUltimaVenda(item: ItemParado): string {
  const { ultima_venda: data, dias_sem_venda: dias } = item
  if (!data || dias === null) return 'sem venda registrada'
  return `${formatarData(data)} (há ${formatarNumero(dias)} ${dias === 1 ? 'dia' : 'dias'})`
}

/** Do maior capital para o menor; empate, por SKU. */
export function ordenar(itens: ItemParado[]): ItemParado[] {
  const capital = (i: ItemParado) => (i.capital as number | null) ?? -Infinity
  return [...itens].sort((a, b) => {
    const [ca, cb] = [capital(a), capital(b)]
    if (ca !== cb) return cb > ca ? 1 : -1
    return a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0
  })
}

/** Frase do excedente, igual na Visão geral e em Estoque parado. O valor vem da API. */
export const textoDoExcedente = (valor: number | null) =>
  valor === null
    ? null
    : `Desse total, ${formatarReais(valor)} são excedente: tudo dos produtos descontinuados ou sem venda recente e, nos demais, só o que passa do limite de dias de estoque.`
