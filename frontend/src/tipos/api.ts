// Apelidos curtos para os tipos gerados (api.gerado.ts, criado por `npm run tipos`).
import type { components } from './api.gerado'

type Esquemas = components['schemas']

export type Situacao = Esquemas['Situacao']
export type UltimaCarga = Esquemas['UltimaCarga']
export type Parametros = Esquemas['Parametros']
export type ParametrosResposta = Esquemas['ParametrosResposta']
export type VisaoGeral = Esquemas['VisaoGeral']
export type ComprasSugeridas = Esquemas['ComprasSugeridas']
export type Sugestao = Esquemas['Sugestao']
export type DetalheSku = Esquemas['DetalheSku']
export type DiaSerie = Esquemas['DiaSerie']
export type NaoAvaliadoCompra = Esquemas['NaoAvaliadoCompra']

// Escritos à mão: o /openapi.json não traz os formatos de `detalhes` dos erros.

// De backend/app/esquemas/situacao.py (ErroArquivo e ArquivoComErros): detalhes do 422 arquivos_invalidos.
export interface ErroArquivo {
  linha: number | null // conta o cabeçalho; null = erro do arquivo todo
  campo: string | null
  motivo: string
  como_corrigir: string
}

export interface ArquivoComErros {
  arquivo: string
  situacao: 'ok' | 'com_erro' | 'nao_conferido'
  quantidade_erros: number
  erros_omitidos: number
  erros: ErroArquivo[]
}

// De backend/app/erros_api.py: detalhes do 422 entrada_invalida e do 413.
export interface CampoInvalido {
  campo: string
  motivo: string
}

export interface LimiteDeArquivo {
  arquivo: string
  limite_mb: number
}
