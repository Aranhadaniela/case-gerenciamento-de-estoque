import type { ArquivoComErros, CampoInvalido, LimiteDeArquivo } from '../../src/tipos/api'
import {
  carga,
  cinco,
  comDados,
  erroApi,
  expect,
  simularEnvio,
  simularSituacao,
  test,
  vazia,
} from '../apoio/simular'
import { enviar, escolher, item, NOMES } from '../apoio/tela'
import type { Page, Route } from '@playwright/test'

test.beforeEach(async ({ page }) => {
  await simularSituacao(page, vazia)
  await page.goto('/arquivos')
  await escolher(page, cinco())
})

const grande: LimiteDeArquivo = { arquivo: 'skus.csv', limite_mb: 25 }
const invalidos: CampoInvalido[] = [{ campo: 'vendas', motivo: 'Field required' }]

const casos: { nome: string; falhar: (rota: Route) => Promise<void>; mensagem: string }[] = [
  {
    nome: '403',
    falhar: (r) => r.fulfill({ status: 403, json: erroApi('origem_nao_permitida') }),
    mensagem: 'O endereço usado não é aceito. Abra o app por http://localhost:5173.',
  },
  {
    nome: '409',
    falhar: (r) => r.fulfill({ status: 409, json: erroApi('envio_em_andamento') }),
    mensagem: 'Já há um envio em andamento. Aguarde ele terminar.',
  },
  {
    nome: '413',
    falhar: (r) => r.fulfill({ status: 413, json: erroApi('arquivo_grande_demais', { ...grande }) }),
    mensagem: 'O arquivo skus.csv passa de 25 MB. Nada foi gravado.',
  },
  {
    nome: '422 entrada_invalida',
    falhar: (r) => r.fulfill({ status: 422, json: erroApi('entrada_invalida', invalidos) }),
    mensagem: 'Falta ou não foi aceito: vendas_diarias.csv. Escolha de novo e reenvie.',
  },
  {
    nome: '500',
    falhar: (r) => r.fulfill({ status: 500, json: erroApi('erro_interno') }),
    mensagem: 'Mensagem da API (erro_interno).',
  },
  {
    nome: '503',
    falhar: (r) => r.fulfill({ status: 503, json: erroApi('limite_de_espacos') }),
    mensagem: 'O app está cheio no momento. Tente de novo mais tarde.',
  },
  {
    nome: 'API desligada (sem conexão)',
    falhar: (r) => r.abort('connectionrefused'),
    mensagem: 'Não foi possível falar com o servidor.',
  },
  {
    nome: 'API desligada (falha do proxy)',
    falhar: (r) => r.fulfill({ status: 502, contentType: 'text/plain', body: '' }),
    mensagem: 'Não foi possível falar com o servidor.',
  },
]

async function mantidos(page: Page) {
  // Com erro no último envio, o item diz "Tinha erros" no lugar de "Selecionado".
  for (const nome of NOMES) await expect(item(page, nome)).toContainText(/Selecionado|Tinha erros/)
  await expect(enviar(page)).toBeEnabled()
}

for (const { nome, falhar, mensagem } of casos) {
  test(`${nome}: mensagem clara, arquivos mantidos e nova tentativa`, async ({ page }) => {
    let primeira = true
    await page.route(
      (url) => url.pathname === '/api/dados',
      (rota) => {
        if (!primeira) return rota.fulfill({ json: carga })
        primeira = false
        return falhar(rota)
      },
    )
    await enviar(page).click()
    await expect(page.getByRole('alert')).toContainText(mensagem)
    await mantidos(page)

    await simularSituacao(page, comDados)
    await enviar(page).click()
    await expect(page.getByText('Arquivos aceitos. Os dados foram gravados.')).toBeVisible()
  })
}

test('422: arquivo não conferido não aparece como certo, e erros omitidos são contados', async ({
  page,
}) => {
  const certo = { situacao: 'ok', quantidade_erros: 0, erros_omitidos: 0, erros: [] } as const
  const relatorio: ArquivoComErros[] = [
    {
      arquivo: 'skus.csv',
      situacao: 'com_erro',
      quantidade_erros: 140,
      erros_omitidos: 40,
      erros: [{ linha: null, campo: null, motivo: 'CSV mal formatado', como_corrigir: 'Confira.' }],
    },
    { ...certo, arquivo: 'vendas_diarias.csv', situacao: 'nao_conferido', erros: [] },
    { ...certo, arquivo: 'fornecedores.csv', erros: [] },
  ]
  await simularEnvio(page, 422, erroApi('arquivos_invalidos', relatorio))
  await enviar(page).click()

  await expect(page.getByRole('heading', { name: 'vendas_diarias.csv: Não conferido' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'vendas_diarias.csv: Sem erros' })).toBeHidden()
  await expect(page.getByRole('heading', { name: 'fornecedores.csv: Sem erros' })).toBeVisible()
  await expect(page.getByText('140 erros')).toBeVisible()
  await expect(page.getByText('Ficaram fora da lista: 40.')).toBeVisible()
  await expect(page.getByText('Linha: arquivo todo')).toBeVisible()
  await expect(page.getByText('1 erro entre os listados')).toBeVisible()
  await mantidos(page)
})

const repetido = (linha: number) => ({
  linha,
  campo: 'data',
  motivo: 'data inválida em data (esperado AAAA-MM-DD)',
  como_corrigir: 'Escreva a data como AAAA-MM-DD.',
})

test('34 erros iguais viram um grupo, com 5 linhas de exemplo e todas ao abrir', async ({ page }) => {
  const erros = Array.from({ length: 34 }, (_, i) => repetido(i + 2))
  await simularEnvio(
    page,
    422,
    erroApi('arquivos_invalidos', [
      { arquivo: 'vendas_diarias.csv', situacao: 'com_erro', quantidade_erros: 34, erros_omitidos: 0, erros },
    ] satisfies ArquivoComErros[]),
  )
  await enviar(page).click()

  const grupos = page.getByRole('list', { name: 'Erros de vendas_diarias.csv' }).getByRole('listitem')
  await expect(grupos).toHaveCount(1)
  await expect(grupos).toContainText('· 34 erros')
  await expect(grupos).not.toContainText('entre os listados')
  await expect(grupos).toContainText('Como corrigir: Escreva a data como AAAA-MM-DD.')
  await expect(grupos.getByText('Linhas: 2, 3, 4, 5, 6…')).toBeVisible()
  const todas = grupos.getByText(erros.map((e) => e.linha).join(', '), { exact: true })
  await expect(todas).toBeHidden()
  await grupos.getByText('Ver todas as linhas').click()
  await expect(todas).toBeVisible()
})

test('com erros omitidos, a quantidade do grupo é só a dos listados', async ({ page }) => {
  await simularEnvio(
    page,
    422,
    erroApi('arquivos_invalidos', [
      {
        arquivo: 'vendas_diarias.csv',
        situacao: 'com_erro',
        quantidade_erros: 340,
        erros_omitidos: 240,
        erros: Array.from({ length: 100 }, (_, i) => repetido(i + 2)),
      },
    ] satisfies ArquivoComErros[]),
  )
  await enviar(page).click()
  await expect(page.getByText('· 100 erros entre os listados')).toBeVisible()
  await expect(page.getByText('Só 100 estão listados.')).toBeVisible()
  await expect(page.getByText('Ver todas as linhas listadas')).toBeVisible()
})
