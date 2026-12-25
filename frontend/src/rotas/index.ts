import { createRouter, createWebHistory, type RouteLocationNormalized } from 'vue-router'
import { useSituacao } from '@/composables/useSituacao'
import Arquivos from '@/paginas/Arquivos.vue'
import Compras from '@/paginas/Compras.vue'
import FichaSku from '@/paginas/FichaSku.vue'
import EstoqueParado from '@/paginas/EstoqueParado.vue'
import EmConstrucao from '@/paginas/EmConstrucao.vue'
import NaoEncontrada from '@/paginas/NaoEncontrada.vue'
import Parametros from '@/paginas/Parametros.vue'
import VisaoGeral from '@/paginas/VisaoGeral.vue'
import type { Situacao } from '@/tipos/api'

declare module 'vue-router' {
  interface RouteMeta {
    titulo: string
    grupo?: 'Decidir' | 'Configurar' // grupo no menu; as de Decidir exigem dados e parâmetros
  }
}

const decidir = (path: string, titulo: string) => ({
  path,
  component: EmConstrucao,
  meta: { titulo, grupo: 'Decidir' as const },
})

export const telas = [
  { ...decidir('/', 'Visão geral'), component: VisaoGeral },
  decidir('/preparar-pedidos', 'Preparar pedidos'),
  { ...decidir('/compras', 'Compras'), component: Compras },
  { ...decidir('/estoque-parado', 'Estoque parado'), component: EstoqueParado },
  decidir('/ruptura', 'Ruptura'),
  decidir('/simulador', 'Simulador'),
  { path: '/arquivos', component: Arquivos, meta: { titulo: 'Arquivos', grupo: 'Configurar' as const } },
  { path: '/parametros', component: Parametros, meta: { titulo: 'Parâmetros', grupo: 'Configurar' as const } },
]

const rotas = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    ...telas,
    {
      path: '/skus/:sku',
      name: 'ficha',
      component: FichaSku,
      meta: { titulo: 'Ficha do produto', grupo: 'Decidir' },
    },
    { path: '/:caminho(.*)*', component: NaoEncontrada, meta: { titulo: 'Página não encontrada' } },
  ],
})

/** A ficha se abre de mais de uma tela: `?de=` diz para qual voltar. */
export function origemDaFicha(consulta: RouteLocationNormalized['query']) {
  return consulta.de === 'estoque-parado'
    ? { caminho: '/estoque-parado', nome: 'Estoque parado' }
    : { caminho: '/compras', nome: 'Compras' }
}

/** Para onde levar quem não pode ver a rota. null = pode ficar. */
export function desvio(rota: RouteLocationNormalized, situacao: Situacao | null): string | null {
  if (rota.meta.grupo !== 'Decidir' || !situacao) return null
  if (!situacao.tem_dados) return '/arquivos'
  return situacao.tem_parametros ? null : '/parametros'
}

rotas.beforeEach(async (para) => {
  const { situacao, garantir } = useSituacao()
  const consulta = garantir()
  // Só as telas de Decidir dependem da resposta para escolher o destino.
  if (para.meta.grupo === 'Decidir') await consulta
  return desvio(para, situacao.value) ?? true
})

rotas.afterEach((para, _, falha) => {
  if (falha) return // a troca de tela foi cancelada
  document.title = `${para.meta.titulo} · Decisão de estoque`
})

export default rotas
