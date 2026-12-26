import { utimesSync, writeFileSync } from 'node:fs'
import { arquivo, carga, cinco, comDados, expect, simularSituacao, test, vazia } from '../apoio/simular'
import { enviar, escolher, item } from '../apoio/tela'

test.beforeEach(async ({ page }) => {
  await simularSituacao(page, vazia)
  await page.goto('/arquivos')
})

test('avisa sobre nome não reconhecido, arquivo que não é CSV e repetido', async ({ page }) => {
  await escolher(page, [arquivo('produtos.csv'), arquivo('notas.txt'), arquivo('skus.csv')])
  await expect(page.getByText('“produtos.csv” não é um dos 5 arquivos. Use um dos nomes da lista.')).toBeVisible()
  await expect(page.getByText('“notas.txt” não é um arquivo CSV.')).toBeVisible()
  await expect(item(page, 'skus.csv')).toContainText('Selecionado')

  await escolher(page, arquivo('skus.csv'))
  await expect(page.getByText('skus.csv repetido: ficou o último escolhido.')).toBeVisible()
})

test('trocar e remover', async ({ page }) => {
  await escolher(page, cinco())
  await expect(enviar(page)).toBeEnabled()

  await escolher(page, arquivo('compras.csv'), 'Trocar skus.csv')
  await expect(page.getByText('Aqui vai skus.csv. Você escolheu “compras.csv”.')).toBeVisible()
  await escolher(page, arquivo('skus.csv'), 'Trocar skus.csv')
  await expect(item(page, 'skus.csv')).toContainText('Selecionado')
  await expect(enviar(page)).toBeEnabled()

  await page.getByRole('button', { name: 'Remover skus.csv' }).click()
  await expect(item(page, 'skus.csv')).toContainText('Falta enviar')
  await expect(enviar(page)).toBeDisabled()
})

test('arrastar e soltar (evento simulado)', async ({ page }) => {
  const dados = await page.evaluateHandle(
    (nomes) => {
      const transferencia = new DataTransfer()
      for (const nome of nomes) transferencia.items.add(new File(['coluna\nvalor\n'], nome))
      return transferencia
    },
    cinco().map((a) => a.name),
  )
  const area = page.getByText('Arraste os arquivos para cá ou')
  await area.dispatchEvent('dragover', { dataTransfer: dados })
  await area.dispatchEvent('drop', { dataTransfer: dados })
  await expect(enviar(page)).toBeEnabled()
})

test('dois cliques em Enviar geram uma só chamada', async ({ page }) => {
  let chamadas = 0
  let responder = () => {}
  const podeResponder = new Promise<void>((ok) => (responder = ok))
  await page.route(
    (url) => url.pathname === '/api/dados',
    async (rota) => {
      chamadas++
      await podeResponder
      await rota.fulfill({ json: carga })
    },
  )
  await escolher(page, cinco())
  await simularSituacao(page, comDados) // o que a API responderá depois do envio

  await enviar(page).dblclick()
  await expect(page.getByText('Conferindo os arquivos...')).toBeVisible()
  await expect(enviar(page)).toBeDisabled()
  responder()

  await expect(page.getByText('Arquivos aceitos. Os dados foram gravados.')).toBeVisible()
  expect(chamadas).toBe(1)
})

test('arquivo alterado no disco depois de escolhido: pede para escolher de novo', async ({
  page,
}, informacoes) => {
  const caminho = informacoes.outputPath('skus.csv')
  writeFileSync(caminho, 'coluna\nvalor\n')
  await escolher(page, caminho)
  await escolher(page, cinco().filter((a) => a.name !== 'skus.csv'))
  await expect(enviar(page)).toBeEnabled()

  writeFileSync(caminho, 'coluna\noutro valor\n')
  // Uma data de modificação claramente diferente, sem precisar esperar o relógio andar.
  const depois = new Date(Date.now() + 60_000)
  utimesSync(caminho, depois, depois)

  await enviar(page).click() // nada chega à API: o teste falharia se chegasse
  await expect(page.getByRole('alert')).toContainText(
    'Não foi possível ler skus.csv. Escolha o arquivo de novo.',
  )
  await expect(item(page, 'skus.csv')).toContainText('Escolha de novo')
  await expect(item(page, 'compras.csv')).toContainText('Selecionado')
  await expect(enviar(page)).toBeDisabled()
})
