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

  const corpo = lerJson(resposta.status, texto)
  if (resposta.ok) return corpo as T
  throw erroDoCorpo(resposta.status, corpo)
}

/** Como chamar, para respostas que são um arquivo. Os erros saem iguais. */
export async function baixar(caminho: string, nomePadrao: string, opcoes?: RequestInit) {
  let resposta: Response
  let conteudo: Blob
  try {
    resposta = await fetch(caminho, opcoes)
    conteudo = await resposta.blob()
  } catch {
    throw new ErroApi(0, 'api_desligada', SEM_API)
  }
  if (!resposta.ok) throw erroDoCorpo(resposta.status, lerJson(resposta.status, await conteudo.text()))

  const cabecalho = resposta.headers.get('Content-Disposition') ?? ''
  const nome = /filename="?([^";]+)"?/i.exec(cabecalho)?.[1] ?? nomePadrao
  return { conteudo, nome }
}

function lerJson(status: number, texto: string): unknown {
  try {
    return JSON.parse(texto)
  } catch {
    // Com a API desligada, o proxy responde um erro 5xx que não é JSON.
    if (status >= 500) throw new ErroApi(status, 'api_desligada', SEM_API)
    throw new ErroApi(status, 'resposta_invalida', 'O servidor respondeu de um jeito inesperado.')
  }
}

function erroDoCorpo(status: number, corpo: unknown): ErroApi {
  const erro = corpo as { codigo?: string; mensagem?: string; detalhes?: unknown } | null
  return new ErroApi(
    status,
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
