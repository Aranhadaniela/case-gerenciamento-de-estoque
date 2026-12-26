import { simularCompras } from '../apoio/compras'
import {
  comDados,
  erroApi,
  expect,
  simularParametros,
  simularSituacao,
  test,
  vazia,
} from '../apoio/simular'

test('falha ao consultar: mostra o erro, e "Tentar de novo" recupera', async ({ page }) => {
  let ligada = false
  await page.route(
    (url) => url.pathname === '/api/situacao',
    (rota) =>
      ligada
        ? rota.fulfill({ json: comDados })
        : rota.fulfill({ status: 500, json: erroApi('erro_interno') }),
  )
  await page.goto('/arquivos')
  await expect(page.getByRole('alert')).toContainText('Mensagem da API (erro_interno).')
  // Falha não é falta de dados.
  await expect(page.getByRole('button', { name: 'Escolher arquivos' })).toBeHidden()

  ligada = true
  await page.getByRole('button', { name: 'Tentar de novo' }).click()
  await expect(page.getByText('Última carga:')).toBeVisible()
})

test('falha em uma tela de Decidir não leva para Arquivos, e depois aplica o bloqueio', async ({
  page,
}) => {
  let ligada = false
  await page.route(
    (url) => url.pathname === '/api/situacao',
    (rota) => (ligada ? rota.fulfill({ json: vazia }) : rota.abort()),
  )
  await page.goto('/compras')
  await expect(page.getByRole('alert')).toContainText('Não foi possível falar com o servidor.')
  await expect(page).toHaveURL('/compras')

  ligada = true
  await page.getByRole('button', { name: 'Tentar de novo' }).click()
  await expect(page).toHaveURL('/arquivos')
})

test('carga sem registro', async ({ page }) => {
  await simularSituacao(page, { ...comDados, ultima_carga: null })
  await page.goto('/arquivos')
  await expect(page.getByText('Não há registro da carga.')).toBeVisible()
})

test('espaço expirado', async ({ page }) => {
  await simularSituacao(page, { ...vazia, espaco: { expira_em: null, expirado: true } })
  await page.goto('/arquivos')
  await expect(page.getByText('Seus dados anteriores venceram.')).toBeVisible()
})

test('tipo de ajuste desconhecido mostra o texto da API', async ({ page }) => {
  await simularSituacao(page, {
    ...comDados,
    ultima_carga: {
      ...comDados.ultima_carga!,
      ajustes: [{ tipo: 'tipo_que_nao_existe', quantidade: 7, explicacao: 'ajuste novo da API' }],
    },
  })
  await page.goto('/arquivos')
  await page.getByText('Ajustes automáticos (1)').click()
  await expect(page.getByText('ajuste novo da API')).toBeVisible()
})

test.describe('bloqueios', () => {
  test('sem dados, /compras leva para /arquivos', async ({ page }) => {
    await simularSituacao(page, vazia)
    await page.goto('/compras')
    await expect(page).toHaveURL('/arquivos')
  })

  test('com dados e sem parâmetros, leva para /parametros', async ({ page }) => {
    await simularSituacao(page, comDados)
    await simularParametros(page)
    await page.goto('/compras')
    await expect(page).toHaveURL('/parametros')
    await expect(page.getByRole('heading', { name: 'Parâmetros' })).toBeVisible()
  })

  test('com dados e parâmetros, abre', async ({ page }) => {
    await simularSituacao(page, { ...comDados, tem_parametros: true })
    await simularCompras(page)
    await page.goto('/compras')
    await expect(page.getByRole('heading', { name: 'Compras' })).toBeVisible()
    await expect(page).toHaveURL('/compras')
  })
})

test('apagar com 409 explica o motivo e mantém os dados', async ({ page }) => {
  await simularSituacao(page, comDados)
  await page.route(
    (url) => url.pathname === '/api/espaco',
    (rota) => rota.fulfill({ status: 409, json: erroApi('rodada_em_andamento') }),
  )
  await page.goto('/arquivos')
  await page.getByRole('button', { name: 'Apagar meus dados' }).click()
  await page.getByRole('button', { name: 'Sim, apagar tudo' }).click()

  await expect(page.getByRole('alert')).toContainText(
    'Há um envio ou uma rodada em andamento. Tente apagar de novo daqui a pouco.',
  )
  await expect(page.getByText('Última carga:')).toBeVisible()
  await expect(
    page.getByRole('listitem').filter({ has: page.getByText('skus.csv', { exact: true }) }),
  ).toContainText('Enviado · 1.200 linhas')
})
