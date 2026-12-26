// Os códigos do agente em texto simples. Um código novo nunca quebra a tela.
import type { ErroApi } from '@/api/cliente'
import type { Rascunho } from '@/tipos/api'
import { formatarNumero } from './formatos'
import { porcento } from './textosDoSimulador'

const SITUACOES: Record<Rascunho['status'], string> = {
  pendente: 'Para revisar',
  aprovado: 'Aprovado',
  descartado: 'Descartado',
  substituido: 'Substituído',
}
export const textoDaSituacaoDoRascunho = (status: string) =>
  SITUACOES[status as Rascunho['status']] ?? status

const FERRAMENTAS: Record<string, string> = {
  listar_compras: 'Olhou as sugestões de compra',
  detalhar_skus: 'Olhou produtos em detalhe',
  ver_pedidos_em_aberto: 'Olhou os pedidos em aberto',
  listar_estoque_parado: 'Olhou o estoque parado',
  comparar_niveis_servico: 'Comparou níveis de serviço',
  criar_rascunho: 'Montou um rascunho',
  segurar_sugestao: 'Segurou uma compra',
  recomendar_nivel: 'Avaliou o nível de serviço',
  concluir: 'Concluiu',
  modelo: 'Resposta da IA',
  limite: 'Limite atingido',
}
/** Um nome que a tela não conhece aparece como veio. */
export const textoDaFerramenta = (nome: string) => FERRAMENTAS[nome] ?? nome

const AO_RODAR: Record<string, string> = {
  dados_proprios_bloqueados: 'O envio de dados à IA não foi liberado neste app.',
  confirmacao_necessaria: 'Marque a caixa que confirma o envio e tente de novo.',
  rodada_em_andamento:
    'Já há uma preparação em andamento. Espere ela terminar e confira o resultado.',
  dados_mudaram_durante_rodada:
    'Os dados ou os parâmetros mudaram durante a preparação. Nada foi gravado: prepare de novo.',
  limite_rodadas_espaco:
    'Você já usou as suas preparações das últimas 24 horas. Tente mais tarde.',
  limite_rodadas_total:
    'O app já usou todas as preparações das últimas 24 horas, somando todos os visitantes. Tente mais tarde.',
  ia_limite_atingido:
    'O serviço de IA informou que o limite de uso dele foi atingido. Tente mais tarde.',
  ia_indisponivel:
    'O serviço de IA não respondeu ou recusou o pedido. O resto do app continua funcionando. Tente de novo em alguns minutos.',
  ia_nao_configurada: 'A IA não está configurada neste app. O resto continua funcionando.',
}
export const textoAoRodar = (erro: ErroApi) => AO_RODAR[erro.codigo] ?? erro.message

const AO_DECIDIR: Record<string, string> = {
  rascunho_desatualizado:
    'Os dados ou os parâmetros mudaram desde esta preparação. Prepare os pedidos de novo.',
  rascunho_indisponivel:
    'Este rascunho foi descartado ou substituído, ou tem compras já aprovadas em outro. Atualize a tela.',
  compra_anterior_pendente: 'Aprove antes a compra anterior do mesmo produto.',
  compra_posterior_aprovada:
    'Descarte antes a compra posterior do mesmo produto, que já está aprovada.',
  rodada_em_andamento: 'Há uma preparação em andamento. Espere terminar e tente de novo.',
  rascunho_nao_encontrado: 'Este rascunho não existe mais. Atualize a tela.',
  api_desligada: 'Não deu para falar com o servidor. Atualize a tela para ver como ficou.',
}
/** `status`: o do rascunho quando a pessoa decidiu. */
export function textoAoDecidir(erro: ErroApi, status?: Rascunho['status']) {
  // Só o descarte se decide sobre um aprovado: dizer que ele continua assim.
  if (erro.codigo === 'rascunho_desatualizado' && status === 'aprovado') {
    return 'Os dados ou os parâmetros mudaram desde que este pedido foi preparado, e por isso ele não pode mais ser descartado. Ele continua aprovado.'
  }
  return AO_DECIDIR[erro.codigo] ?? erro.message
}

const contar = (n: number, um: string, varios: string) =>
  n === 1 ? `1 ${um}` : `${formatarNumero(n)} ${varios}`

export const textoDasSeguradas = (n: number) => `O agente segurou ${contar(n, 'compra', 'compras')}`

export const textoDaAntecipacao = (dias: number, custo: string) =>
  `Compra antecipada em ${contar(dias, 'dia', 'dias')}. Custo de antecipar: ${custo}.`

/**
 * O resumo de um passo com nomes no lugar dos códigos internos: "SKU-004#1" vira o nome do produto
 * (ou só o código) e "uniforme_0.98" vira "98% para todos". `nomes`: descrição por SKU.
 */
export function textoDoPasso(resumo: string, nomes: ReadonlyMap<string, string>): string {
  let texto = resumo
    .replace(/uniforme_(\d+(?:\.\d+)?)/g, (_, nivel: string) => `${porcento(Number(nivel))} para todos`)
    .replace(/\bnivel_em_uso\b/g, 'nível em uso')
    .replace(/\bpor_classe\b/g, 'nível por classe') // preparações antigas
  // Os códigos maiores primeiro: um pode conter outro.
  for (const [sku, nome] of [...nomes].sort((a, b) => b[0].length - a[0].length)) {
    texto = texto.replace(new RegExp(`${escapar(sku)}#\\d+`, 'g'), () => nome)
  }
  return texto.replace(/#\d+(?!\d)/g, '')
}

const escapar = (t: string) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
