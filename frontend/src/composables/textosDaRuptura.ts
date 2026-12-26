// As frases da tela Ruptura. Um dia sem estimativa não entra nas perdas da API: nunca é perda zero.
import { formatarNumero, SEM_CALCULO } from './formatos'

/**
 * Zero com dias sem estimativa não é "nada perdido": não se sabe quanto foi.
 * A mesma regra vale na Ruptura e na Visão geral.
 */
export const perdaIncalculavel = (d: { receita_perdida: number; dias_sem_estimativa: number }) =>
  d.receita_perdida === 0 && d.dias_sem_estimativa > 0

/** "2 dos 6 dias ficaram sem estimativa" */
export function avisoDeDias(d: { dias_ruptura: number; dias_sem_estimativa: number }): string | null {
  const { dias_sem_estimativa: sem, dias_ruptura: total } = d
  if (!sem) return null
  if (sem >= total) {
    return total === 1
      ? 'O único dia ficou sem estimativa'
      : `Os ${formatarNumero(total)} dias ficaram sem estimativa`
  }
  const verbo = sem === 1 ? 'ficou' : 'ficaram'
  return `${formatarNumero(sem)} dos ${formatarNumero(total)} dias ${verbo} sem estimativa`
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
