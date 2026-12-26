// Envio dos CSVs. Se um dia forem compactados antes de sair, a mudança é só aqui.
import type { UltimaCarga } from '@/tipos/api'
import { chamar, ErroApi } from './cliente'

export const ARQUIVOS = [
  { campo: 'skus', nome: 'skus.csv' },
  { campo: 'fornecedores', nome: 'fornecedores.csv' },
  { campo: 'vendas', nome: 'vendas_diarias.csv' },
  { campo: 'estoque', nome: 'estoque_diario.csv' },
  { campo: 'compras', nome: 'compras.csv' },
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
