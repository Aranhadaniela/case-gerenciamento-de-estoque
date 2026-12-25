// A série da API no formato do gráfico, e o resumo em texto. Sem dependências, para ser testada.
export interface Dia {
  data: string
  estoque: number | null
  ruptura: boolean
  campanha: boolean
}

export function serieDoGrafico(dias: Dia[]) {
  return {
    datas: dias.map((d) => d.data),
    // null continua null: vira um vão na linha, nunca zero.
    estoque: dias.map((d) => d.estoque),
    // Um dia entre dois vãos não tem linha: precisa de um ponto para aparecer.
    isolados: dias.map(
      (d, i) =>
        d.estoque !== null && (dias[i - 1]?.estoque ?? null) === null && (dias[i + 1]?.estoque ?? null) === null,
    ),
    ruptura: dias.map((d) => (d.ruptura ? 1 : null)),
    campanha: dias.map((d) => (d.campanha ? 1 : null)),
  }
}

export function resumoDaSerie(dias: Dia[]): string {
  if (!dias.length) return 'Não há dias para mostrar.'
  const contar = (quais: (d: Dia) => boolean) => dias.filter(quais).length
  const plural = (n: number) => (n === 1 ? '1 dia' : `${n} dias`)
  const faltas = contar((d) => d.ruptura)
  const campanhas = contar((d) => d.campanha)
  const vazios = contar((d) => d.estoque === null)
  const frases = [
    faltas
      ? `Faltou estoque em ${faltas} dos ${plural(dias.length)}.`
      : `Não faltou estoque nos ${plural(dias.length)} mostrados.`,
  ]
  if (dias.length === 1) frases[0] = faltas ? 'Faltou estoque no único dia mostrado.' : 'Não faltou estoque no único dia mostrado.'
  if (campanhas) frases.push(`Houve campanha em ${plural(campanhas)}.`)
  if (vazios) frases.push(`Sem leitura de estoque em ${plural(vazios)}.`)
  return frases.join(' ')
}
