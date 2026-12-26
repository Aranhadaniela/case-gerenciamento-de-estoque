// IA falsa dos testes de integração: responde no formato /chat/completions, com um roteiro fixo.
// Só escuta em 127.0.0.1 e guarda o que recebeu, para os testes conferirem (GET /recebido).
import { createServer } from 'node:http'

const recebido = []

const chamada = (nome, args, n) => ({
  id: `call_${n}`,
  type: 'function',
  function: { name: nome, arguments: JSON.stringify(args) },
})

/** 1ª resposta: pede as compras próximas e os cenários. 2ª: monta um rascunho por fornecedor e conclui. */
function responder({ messages }) {
  const respostas = messages.filter((m) => m.role === 'tool')
  if (!respostas.length) {
    return [
      chamada('listar_compras', { grupo: 'proximas', limite: 50 }, 0),
      chamada('comparar_niveis_servico', {}, 1),
    ]
  }
  const resumo = JSON.parse(messages[1].content.slice(messages[1].content.indexOf('\n') + 1))
  const proximas = JSON.parse(respostas[0].content).sugestoes
  const porFornecedor = new Map()
  const juntar = (x) => {
    if (!porFornecedor.has(x.fornecedor)) porFornecedor.set(x.fornecedor, new Set())
    porFornecedor.get(x.fornecedor).add(x.id)
  }
  resumo.compras_agora.forEach(juntar)
  // Só a primeira compra de cada produto, para não depender de outro rascunho.
  const livres = proximas.filter((x) => x.pode_entrar_no_pedido && x.id.endsWith('#1'))
  livres.forEach(juntar)
  const usados = new Set([...porFornecedor.values()].flatMap((ids) => [...ids]))
  const sobra = proximas.find((x) => !usados.has(x.id))

  // Os riscos saem da lista que o app manda em cada compra.
  const itens = new Map([...resumo.compras_agora, ...proximas].map((x) => [x.id, x]))
  const usados_riscos = []
  const riscosDe = (ids) => {
    const riscos = [...ids].flatMap((id) =>
      (itens.get(id)?.riscos ?? []).map((r) => ({ id, codigo: r.codigo })),
    )
    usados_riscos.push(...riscos)
    return riscos
  }

  return [
    ...[...porFornecedor].map(([fornecedor, ids], n) =>
      chamada(
        'criar_rascunho',
        {
          fornecedor,
          ids: [...ids],
          justificativa: 'Juntar as compras deste fornecedor em um pedido.',
          riscos: riscosDe(ids),
          pedido_ao_fornecedor: 'nenhum',
        },
        n + 2,
      ),
    ),
    ...(sobra ? [chamada('segurar_sugestao', { id: sobra.id, motivo: 'Ainda é cedo.' }, 90)] : []),
    chamada('recomendar_nivel', { cenario: 'uniforme_0.98', justificativa: 'Equilíbrio entre caixa e falta.' }, 91),
    chamada(
      'concluir',
      { resumo: 'Pedidos preparados para revisão.', principal_risco: usados_riscos[0] },
      92,
    ),
  ]
}

createServer((pedido, resposta) => {
  const json = (status, corpo) => {
    resposta.writeHead(status, { 'Content-Type': 'application/json' })
    resposta.end(JSON.stringify(corpo))
  }
  if (pedido.url === '/saude') return json(200, { ok: true })
  if (pedido.url === '/recebido') return json(200, recebido)
  let texto = ''
  pedido.on('data', (parte) => (texto += parte))
  pedido.on('end', () => {
    try {
      const corpo = JSON.parse(texto)
      recebido.push(corpo)
      json(200, { choices: [{ message: { role: 'assistant', content: null, tool_calls: responder(corpo) } }] })
    } catch (erro) {
      console.error(erro)
      json(400, { error: 'pedido que a IA falsa não entende' })
    }
  })
}).listen(8002, '127.0.0.1')
