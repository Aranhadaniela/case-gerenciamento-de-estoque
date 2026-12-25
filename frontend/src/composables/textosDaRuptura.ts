// As frases da tela Ruptura. Um dia sem estimativa não entra nas perdas da API: nunca é perda zero.
import { formatarNumero, SEM_CALCULO } from './formatos'

interface Dias {
  dias_ruptura: number
  dias_sem_estimativa: number
}

/** Nenhum dia tem estimativa: os valores da API são 0, mas não querem dizer zero. */
export const semEstimativa = (d: Dias) =>
  d.dias_ruptura > 0 && d.dias_sem_estimativa >= d.dias_ruptura

/** "2 dos 6 dias ficaram sem estimativa", só quando é uma parte. */
export function avisoDeDias(d: Dias): string | null {
  if (!d.dias_sem_estimativa || semEstimativa(d)) return null
  const verbo = d.dias_sem_estimativa === 1 ? 'ficou' : 'ficaram'
  return `${formatarNumero(d.dias_sem_estimativa)} dos ${formatarNumero(d.dias_ruptura)} dias ${verbo} sem estimativa`
}

export function textoDasUnidades(unidades: number | null): string {
  if (unidades === null) return SEM_CALCULO
  if (unidades === 0) return '0'
  if (unidades < 1) return 'menos de 1'
  return `cerca de ${formatarNumero(Math.round(unidades))}`
}

export function textoDaCampanha(dias: number): string {
  const quantos = dias === 1 ? '1 dia foi' : `${formatarNumero(dias)} dias foram`
  return `${quantos} em campanha. A perda real pode ser maior.`
}

export function textoDoTotal(produtos: number, dias: number): string {
  const itens =
    produtos === 1 ? '1 produto ficou em falta' : `${formatarNumero(produtos)} produtos ficaram em falta`
  if (produtos === 1) return `${itens}, por ${dias === 1 ? '1 dia' : `${formatarNumero(dias)} dias`}.`
  return `${itens}, somando ${formatarNumero(dias)} dias.`
}
