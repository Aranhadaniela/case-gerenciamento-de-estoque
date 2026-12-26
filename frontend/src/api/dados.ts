// Envio dos CSVs. Se um dia forem compactados antes de sair, a mudança é só aqui.
import type { UltimaCarga } from '@/tipos/api'
import { chamar, ErroApi } from './cliente'

export const ENDERECO_DOS_EXEMPLOS = '/api/dados/exemplo'

export const ARQUIVOS = [
  {
    campo: 'skus',
    nome: 'skus.csv',
    descricao: 'Cadastro dos produtos: nome, custo, preço e fornecedor.',
    colunas:
      'sku, marca, descricao, categoria, status, custo_unitario, preco_venda, fornecedor, unidade_compra, moq',
    formatos: ['status: "ativo" ou "descontinuado".', 'unidade_compra: "un" ou "cx 12 un".', 'custo_unitario e preco_venda: ponto nos decimais, como 12.50.'],
  },
  {
    campo: 'fornecedores',
    nome: 'fornecedores.csv',
    descricao: 'Código e nome de cada fornecedor.',
    colunas: 'fornecedor, nome_fornecedor',
    formatos: [],
  },
  {
    campo: 'vendas',
    nome: 'vendas_diarias.csv',
    descricao: 'Quanto cada produto vendeu por dia.',
    colunas: 'sku, data, unidades_vendidas, receita',
    formatos: ['data: AAAA-MM-DD, como 2026-01-31.', 'receita: ponto nos decimais, como 12.50.'],
  },
  {
    campo: 'estoque',
    nome: 'estoque_diario.csv',
    descricao: 'Quanto havia de cada produto por dia.',
    colunas: 'sku, data, estoque_disponivel',
    formatos: ['data: AAAA-MM-DD, como 2026-01-31.'],
  },
  {
    campo: 'compras',
    nome: 'compras.csv',
    descricao: 'Pedidos de compra, recebidos e em aberto.',
    colunas: 'po_id, fornecedor, sku, data_pedido, data_recebimento, quantidade, unidade',
    formatos: ['data_pedido e data_recebimento: AAAA-MM-DD, como 2026-01-31.', 'unidade: "un" ou "cx 12 un".'],
  },
] as const

export type Campo = (typeof ARQUIVOS)[number]['campo']
export type Selecao = Partial<Record<Campo, File>>

export async function enviarDados(selecao: Selecao): Promise<UltimaCarga> {
  const formulario = new FormData()
  for (const { campo, nome } of ARQUIVOS) {
    const arquivo = selecao[campo]
    if (!arquivo) continue
    // Ler antes de enviar: se o arquivo mudou no computador, o navegador falha aqui,
    // e dá para dizer qual é (no meio do fetch pareceria falta de conexão).
    let conteudo: ArrayBuffer
    try {
      conteudo = await arquivo.arrayBuffer()
    } catch {
      throw new ErroApi(0, 'arquivo_ilegivel', `Não foi possível ler ${nome}. Escolha o arquivo de novo.`, {
        campo,
      })
    }
    formulario.append(campo, new Blob([conteudo], { type: 'text/csv' }), nome)
  }
  return chamar<UltimaCarga>('/api/dados', { method: 'POST', body: formulario })
}

/** Carrega os dados fictícios neste espaço (só para quem ainda não tem dados). */
export function carregarDemonstracao(): Promise<UltimaCarga> {
  return chamar<UltimaCarga>('/api/dados/exemplo', { method: 'POST' })
}
