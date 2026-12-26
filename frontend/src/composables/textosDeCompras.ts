// Os códigos da API em texto simples. Um código novo nunca quebra a tela.
import type { NaoAvaliadoCompra, Sugestao } from '@/tipos/api'
import { formatarData, formatarNumero, SEM_CALCULO } from './formatos'

export type Grupo = Sugestao['grupo']

export const GRUPOS: {
  id: Grupo
  nome: string
  explicacao: string
  explicacaoDeUma: string
  vazio: string
}[] = [
  {
    id: 'agora',
    nome: 'Pedir agora',
    explicacao: 'Cabem no orçamento e precisam ser pedidas já no primeiro dia.',
    explicacaoDeUma: 'Cabe no orçamento e precisa ser pedida já no primeiro dia.',
    vazio: 'Nenhuma compra para pedir agora.',
  },
  {
    id: 'proximas',
    nome: 'Próximas',
    explicacao: 'Cabem no orçamento e podem ser pedidas mais para a frente.',
    explicacaoDeUma: 'Cabe no orçamento e pode ser pedida mais para a frente.',
    vazio: 'Nenhuma compra para os próximos dias.',
  },
  {
    id: 'fora_do_orcamento',
    nome: 'Fora do orçamento',
    explicacao: 'Não entraram no orçamento. O motivo aparece em cada uma.',
    explicacaoDeUma: 'Não entrou no orçamento. O motivo aparece nela.',
    vazio: 'Nenhuma compra ficou fora do orçamento.',
  },
]

type Motivo = NonNullable<Sugestao['motivo_orcamento']>
const MOTIVOS: Record<Motivo, string> = {
  nao_cabe_no_saldo: 'Não cabe no orçamento',
  margem_negativa_ou_zero: 'Margem negativa ou zero',
  depende_da_compra_anterior: 'Depende da compra anterior',
}

export const textoDoMotivo = (codigo: string): string =>
  MOTIVOS[codigo as Motivo] ?? 'Motivo que esta tela ainda não conhece.'

export function textoDoAlerta(codigo: string, acaba: string | null): string {
  switch (codigo) {
    case 'chegada_apos_fim_do_estoque':
      return acaba
        ? `Chega depois que o estoque acaba, em ${formatarData(acaba)}.`
        : 'Chega depois que o estoque acaba.'
    case 'lote_minimo_acima_da_cobertura':
      return 'Lote mínimo muito grande para a demanda.'
    case 'margem_negativa_ou_zero':
      return 'Margem negativa ou zero.'
    case 'pouco_historico':
      return 'Pouco histórico de vendas.'
    default:
      return 'Há um aviso que esta tela ainda não conhece.'
  }
}

type SemAvaliacao = NaoAvaliadoCompra['motivos'][number]
const SEM_AVALIACAO: Record<SemAvaliacao, string> = {
  sem_demanda_conhecida: 'não há dias suficientes para saber quanto vende',
  sem_lead_time: 'não se sabe o prazo de entrega',
  sem_leitura_de_estoque: 'não há leitura de estoque na data mais recente',
}

export function textoSemAvaliacao(codigos: string[]): string {
  const textos = codigos.map((c) => SEM_AVALIACAO[c as SemAvaliacao] ?? 'motivo desconhecido')
  const junto = textos.join('; ')
  return `${junto.charAt(0).toUpperCase()}${junto.slice(1)}.`
}

export function textoDosAprovadosAntes(n: number): string {
  const quantos =
    n === 1 ? 'Há 1 pedido aprovado' : `Há ${formatarNumero(n)} pedidos aprovados`
  return `${quantos} antes de os dados ou os parâmetros mudarem. As compras dele${n === 1 ? '' : 's'} não aparecem como "Já aprovada" nesta lista: confira antes de comprar de novo.`
}

/** "24 un (2 caixas)" */
export function textoDaQuantidade(unidades: number | null, caixas: number | null): string {
  if (unidades === null) return SEM_CALCULO
  // \u00a0 não quebra linha: o número não se separa da sua unidade.
  const texto = `${formatarNumero(unidades)}\u00a0un`
  if (caixas === null) return texto
  return `${texto} (${formatarNumero(caixas)}\u00a0${caixas === 1 ? 'caixa' : 'caixas'})`
}

const comparar = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0)

/** As do grupo, na ordem da tela. Empate total mantém a ordem da API. */
export function doGrupo(sugestoes: Sugestao[], grupo: Grupo): Sugestao[] {
  const lista = sugestoes.filter((s) => s.grupo === grupo)
  const porData = (a: Sugestao, b: Sugestao) =>
    comparar(a.data_limite, b.data_limite) || comparar(a.sku, b.sku)
  if (grupo !== 'fora_do_orcamento') return lista.sort(porData)

  // Fora do orçamento: as compras do mesmo produto ficam juntas. O produto vale a maior margem
  // protegida entre as suas; sem nenhuma margem calculada, vai para o fim.
  const maior = new Map<string, number>()
  for (const s of lista) {
    const margem = (s.margem_protegida as number | null) ?? -Infinity
    maior.set(s.sku, Math.max(maior.get(s.sku) ?? -Infinity, margem))
  }
  return lista.sort((a, b) => {
    const [ma, mb] = [maior.get(a.sku)!, maior.get(b.sku)!]
    const porMargem = ma === mb ? 0 : mb > ma ? 1 : -1
    return porMargem || comparar(a.sku, b.sku) || porData(a, b)
  })
}

export interface Produto {
  sku: string
  descricao: string
  fornecedor: string
  sugestoes: Sugestao[]
}

/** Junta as do mesmo SKU. A lista já vem de doGrupo, com elas vizinhas e na ordem da tela. */
export function porProduto(lista: Sugestao[]): Produto[] {
  const produtos: Produto[] = []
  for (const s of lista) {
    const ultimo = produtos.at(-1)
    if (ultimo?.sku === s.sku) ultimo.sugestoes.push(s)
    else {
      const { sku, descricao, fornecedor } = s
      produtos.push({ sku, descricao, fornecedor, sugestoes: [s] })
    }
  }
  return produtos
}
