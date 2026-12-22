// O único lugar do projeto que chama fetch.

export class ErroApi extends Error {
  status: number // 0 = o pedido não chegou a ter resposta
  codigo: string
  detalhes: unknown

  constructor(status: number, codigo: string, mensagem: string, detalhes: unknown = null) {
    super(mensagem)
    this.name = 'ErroApi'
    this.status = status
    this.codigo = codigo
    this.detalhes = detalhes
  }
}

const SEM_API = 'Não foi possível falar com o servidor. Confira se a API está ligada e tente de novo.'

export async function chamar<T>(caminho: string, opcoes?: RequestInit): Promise<T> {
  let resposta: Response
  let texto: string
  try {
    resposta = await fetch(caminho, opcoes)
    if (resposta.status === 204) return undefined as T
    texto = await resposta.text()
  } catch {
    throw new ErroApi(0, 'api_desligada', SEM_API)
  }

  let corpo: unknown
  try {
    corpo = JSON.parse(texto)
  } catch {
    // Com a API desligada, o proxy responde um erro 5xx que não é JSON.
    if (resposta.status >= 500) throw new ErroApi(resposta.status, 'api_desligada', SEM_API)
    throw new ErroApi(resposta.status, 'resposta_invalida', 'O servidor respondeu de um jeito inesperado.')
  }

  if (resposta.ok) return corpo as T

  const erro = corpo as { codigo?: string; mensagem?: string; detalhes?: unknown } | null
  throw new ErroApi(
    resposta.status,
    erro?.codigo ?? 'erro_inesperado',
    erro?.mensagem ?? 'Algo deu errado. Tente de novo.',
    erro?.detalhes,
  )
}

/** Garante que qualquer falha chegue às telas como ErroApi. */
export function comoErroApi(erro: unknown): ErroApi {
  if (erro instanceof ErroApi) return erro
  return new ErroApi(0, 'erro_inesperado', 'Algo deu errado. Tente de novo.')
}
