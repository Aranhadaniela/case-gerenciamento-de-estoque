// Confere a demonstração no container do docker-compose: o zip está na imagem e o app carrega dele.
// Uso (na raiz, com `docker compose up --build -d --wait`):
//   node frontend/e2e/container/demonstracao.ts
// Cria um espaço e o apaga no fim.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'

const ENDERECO = process.env.ENDERECO ?? 'http://localhost:8088'
const resumo = (dados: Uint8Array) => createHash('sha256').update(dados).digest('hex')
const doRepositorio = resumo(
  readFileSync(new URL('../../../docs/exemplo/dados_ficticios.zip', import.meta.url)),
)

const noContainer = execFileSync(
  'docker',
  ['compose', 'exec', '-T', 'app', 'sha256sum', '/app/exemplo/dados_ficticios.zip'],
  { encoding: 'utf8' },
)
assert.equal(noContainer.split(' ')[0], doRepositorio, 'o zip da imagem não é o do repositório')

const carga = await fetch(`${ENDERECO}/api/dados/exemplo`, { method: 'POST' })
assert.equal(carga.status, 200, await carga.clone().text())
const cookie = carga.headers.getSetCookie()[0]!.split(';')[0]!
const pedir = (caminho: string, method = 'GET') =>
  fetch(ENDERECO + caminho, { method, headers: { cookie } })

try {
  const situacao = await (await pedir('/api/situacao')).json()
  assert.deepEqual(
    [situacao.tem_dados, situacao.tem_parametros, situacao.demonstracao, situacao.skus],
    [true, true, true, 30],
  )
  assert.equal((await pedir('/api/visao-geral')).status, 200)
  assert.equal((await pedir('/api/dados/exemplo', 'POST')).status, 409)
  const baixado = await pedir('/api/dados/exemplo')
  assert.equal(resumo(new Uint8Array(await baixado.arrayBuffer())), doRepositorio)
} finally {
  assert.equal((await pedir('/api/espaco', 'DELETE')).status, 204)
}
console.log('Demonstração no container: tudo certo.')
