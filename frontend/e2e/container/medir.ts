// Mede o container do docker-compose num navegador de verdade: memória, tempo e espaço no banco.
// Uso (na raiz, com `docker compose up -d --wait`):
//   node frontend/e2e/container/medir.ts PASTA_DOS_CSVS
// A pasta vem de `python -m scripts.gerar_carga PASTA`. Para medir do zero: `docker compose down -v` antes.
import { execFileSync, spawn } from 'node:child_process'
import { readFileSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { chromium, expect, type BrowserContext, type Page } from '@playwright/test'

const ENDERECO = 'http://localhost:8088'
const pasta = process.argv[2]
if (!pasta) throw new Error('Informe a pasta dos CSVs.')
const CSVS = ['skus', 'fornecedores', 'vendas_diarias', 'estoque_diario', 'compras'].map((n) =>
  join(pasta, `${n}.csv`),
)
const parametros = readFileSync(join(pasta, 'parametros.json'), 'utf8')

const compose = (...args: string[]) =>
  execFileSync('docker', ['compose', ...args], { encoding: 'utf8' }).trim()
const noApp = (arquivo: string) => compose('exec', '-T', 'app', 'cat', `/sys/fs/cgroup/${arquivo}`)
const MB = (bytes: number) => Math.round(bytes / 1024 / 1024)
const banco = () =>
  MB(Number(compose('exec', '-T', 'banco', 'psql', '-U', 'estoque', '-d', 'estoque', '-Atc',
    "select pg_database_size('estoque')")))

// Amostra a memória do container a cada 50 ms, para ter o pico de cada passo.
let pico = 0
compose('exec', '-T', 'app', 'rm', '-f', '/tmp/fim-medicao')
const amostrador = spawn('docker', ['compose', 'exec', '-T', 'app', 'sh', '-c',
  'while [ ! -e /tmp/fim-medicao ]; do cat /sys/fs/cgroup/memory.current; sleep 0.05; done'])
amostrador.stdout.on('data', (d) => {
  for (const linha of String(d).split('\n')) pico = Math.max(pico, Number(linha) || 0)
})

async function passo(nome: string, acao: () => Promise<unknown>) {
  pico = 0
  const inicio = Date.now()
  await acao()
  const segundos = ((Date.now() - inicio) / 1000).toFixed(1)
  await new Promise((r) => setTimeout(r, 300))
  const anon = Number(/^anon (\d+)/m.exec(noApp('memory.stat'))![1])
  console.log(`${nome} | ${segundos} s | pico ${MB(pico)} MB | depois ${MB(anon)} MB (processo) | banco ${banco()} MB`)
}

async function enviar(page: Page) {
  await page.goto(`${ENDERECO}/arquivos`)
  const substituir = page.getByRole('button', { name: 'Substituir arquivos' })
  await expect(substituir.or(page.getByRole('button', { name: 'Enviar arquivos' }))).toBeVisible()
  if (await substituir.isVisible()) await substituir.click()
  await page.locator('input[type=file][multiple]').setInputFiles(CSVS)
  await page.getByRole('button', { name: 'Enviar arquivos' }).click()
  await expect(page.getByText('Arquivos aceitos. Os dados foram gravados.')).toBeVisible({ timeout: 180_000 })
}

async function gravarParametros(page: Page) {
  const status = await page.evaluate(async (corpo) =>
    (await fetch('/api/parametros', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: corpo }))
      .status, parametros)
  expect(status).toBe(200)
}

const TELAS = ['/', '/preparar-pedidos', '/compras', '/estoque-parado', '/ruptura', '/simulador',
  '/skus/SKU-001', '/arquivos', '/parametros']

async function abrir(page: Page, caminho: string, recarregar = false) {
  if (recarregar) await page.reload({ waitUntil: 'networkidle', timeout: 120_000 })
  else await page.goto(ENDERECO + caminho, { waitUntil: 'networkidle', timeout: 120_000 })
  expect(new URL(page.url()).pathname).toBe(caminho) // sem desvio para /arquivos: os dados continuam lá
  await expect(page.locator('h1')).toBeVisible()
  await expect(page.getByText(/^Carregando/)).toHaveCount(0, { timeout: 120_000 })
  await expect(page.getByRole('alert')).toHaveCount(0)
}

async function baixar(page: Page) {
  await abrir(page, '/compras')
  const [download] = await Promise.all([
    page.waitForEvent('download', { timeout: 120_000 }),
    page.getByRole('button', { name: 'Baixar planilha' }).click(),
  ])
  expect(statSync(await download.path()).size).toBeGreaterThan(5000)
}

const navegador = await chromium.launch({ channel: 'chrome' })
const erros: string[] = []
let maisLongo = { ms: 0, pedido: '' }
async function visitante(): Promise<[BrowserContext, Page]> {
  const contexto = await navegador.newContext({ locale: 'pt-BR', acceptDownloads: true })
  const page = await contexto.newPage()
  page.on('requestfinished', (p) => {
    const ms = p.timing().responseEnd
    const caminho = new URL(p.url()).pathname
    if (caminho.startsWith('/api/') && ms > maisLongo.ms) maisLongo = { ms, pedido: `${p.method()} ${caminho}` }
  })
  page.on('response', (r) => r.status() >= 500 && erros.push(`${r.status()} ${new URL(r.url()).pathname}`))
  return [contexto, page]
}

try {
  console.log(`Chrome ${navegador.version()} | tamanhos: ` +
    CSVS.map((c) => `${c.split('/').at(-1)} ${(statSync(c).size / 1e6).toFixed(1)} MB`).join(', '))
  const [contextoA, a] = await visitante()
  await passo('parado, tela inicial aberta', () => a.goto(ENDERECO, { waitUntil: 'networkidle' }))
  await passo('A envia os 5 CSVs', () => enviar(a))
  const [cookie] = await contextoA.cookies()
  console.log(`cookie: ${cookie?.name} Secure=${cookie?.secure} HttpOnly=${cookie?.httpOnly} ` +
    `SameSite=${cookie?.sameSite} domínio=${cookie?.domain}`)
  await passo('A grava os parâmetros', () => gravarParametros(a))
  for (const tela of TELAS) await passo(`A abre ${tela}`, () => abrir(a, tela))
  await abrir(a, '/compras')
  await passo('A recarrega /compras', () => abrir(a, '/compras', true))
  await passo('A baixa a planilha', () => baixar(a))

  const [, b] = await visitante()
  await b.goto(ENDERECO)
  await passo('A e B enviam ao mesmo tempo', () => Promise.all([enviar(a), enviar(b)]))
  await gravarParametros(b)
  for (const tela of TELAS)
    await passo(`A e B abrem ${tela}`, () => Promise.all([abrir(a, tela), abrir(b, tela)]))
  await passo('A e B baixam a planilha', () => Promise.all([baixar(a), baixar(b)]))
  await passo('reenvio simultâneo', () => Promise.all([enviar(a), enviar(b)]))
} finally {
  console.log(`pedido mais demorado (fila + cálculo): ${(maisLongo.ms / 1000).toFixed(1)} s em ${maisLongo.pedido}`)
  console.log(`erros 5xx: ${erros.join(', ') || 'nenhum'}`)
  console.log(`pico total do container: ${MB(Number(noApp('memory.peak')))} MB`)
  console.log(noApp('memory.events').replaceAll('\n', ' '))
  if (!amostrador.killed) compose('exec', '-T', 'app', 'touch', '/tmp/fim-medicao')
  await navegador.close()
}
