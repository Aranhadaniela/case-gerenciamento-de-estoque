// Junta os erros iguais de um arquivo: mesmo campo, motivo e correção; só a linha muda.
import type { ErroArquivo } from '@/tipos/api'

export interface GrupoDeErros {
  campo: string | null
  motivo: string
  como_corrigir: string
  /** Na ordem em que vieram. null = erro do arquivo todo. */
  linhas: (number | null)[]
}

export function agruparErros(erros: ErroArquivo[]): GrupoDeErros[] {
  const grupos = new Map<string, GrupoDeErros>()
  for (const { linha, campo, motivo, como_corrigir } of erros) {
    const chave = JSON.stringify([campo, motivo, como_corrigir])
    const grupo = grupos.get(chave)
    if (grupo) grupo.linhas.push(linha)
    else grupos.set(chave, { campo, motivo, como_corrigir, linhas: [linha] })
  }
  return [...grupos.values()]
}
