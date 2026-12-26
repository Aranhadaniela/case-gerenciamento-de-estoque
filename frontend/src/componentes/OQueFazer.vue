<!-- Três coisas para fazer agora. Sem nada a fazer, a linha diz isso e não tem botão. -->
<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import { formatarNumero, formatarReais, SEM_CALCULO } from '@/composables/formatos'
import { perdaIncalculavel } from '@/composables/textosDaRuptura'
import type { VisaoGeral } from '@/tipos/api'

const props = defineProps<{ visao: VisaoGeral }>()

interface Linha {
  titulo: string
  valor?: string
  frase: string
  botao?: { texto: string; destino: string; principal?: boolean }
}

function compras(): Linha {
  const agora = props.visao.compras.agora
  const { sugestoes, valor, chegam_depois_da_falta: atrasados, ja_aprovadas: feitas } = agora
  const titulo = 'Compras a fazer agora'
  if (sugestoes === 0) {
    if (!feitas) return { titulo, frase: 'Nenhuma compra para fazer agora.' }
    const frase =
      feitas === 1
        ? 'Não falta nenhuma: a compra de agora já foi aprovada.'
        : `Não falta nenhuma: as ${formatarNumero(feitas)} compras de agora já foram aprovadas.`
    return { titulo, frase }
  }
  const aprovadas = !feitas
    ? ''
    : feitas === 1
      ? ' 1 já aprovada.'
      : ` ${formatarNumero(feitas)} já aprovadas.`
  const um = sugestoes === 1
  const quantos = um ? '1 compra.' : `${formatarNumero(sugestoes)} compras.`
  let chegada: string
  if (atrasados === null) chegada = `Quantos chegam depois que o estoque acaba: ${SEM_CALCULO}.`
  else if (um) chegada = atrasados ? 'Chega depois que o estoque acaba.' : 'Chega antes de o estoque acabar.'
  else if (atrasados === 0) chegada = 'Nenhuma chega depois que o estoque acaba.'
  else if (atrasados === 1) chegada = '1 chega depois que o estoque acaba.'
  else chegada = `${formatarNumero(atrasados)} chegam depois que o estoque acaba.`
  return {
    titulo,
    valor: formatarReais(valor),
    frase: `${quantos} ${chegada}${aprovadas}`,
    botao: { texto: 'Preparar pedidos', destino: '/preparar-pedidos', principal: true },
  }
}

function parados(): Linha {
  const { para_decidir: quantos, skus_parados, capital_para_decidir } = props.visao.estoque_parado
  const titulo = 'Estoque parado ainda sem decisão'
  if (skus_parados === 0) return { titulo, frase: 'Nenhum produto parado.' }
  if (quantos === 0) return { titulo, frase: 'Todos os produtos parados já têm decisão.' }
  return {
    titulo,
    valor: formatarReais(capital_para_decidir),
    frase:
      quantos === 1
        ? '1 produto esperando decisão.'
        : `${formatarNumero(quantos)} produtos esperando decisão.`,
    botao: { texto: 'Ver produtos', destino: '/estoque-parado' },
  }
}

function faltas(): Linha {
  const { receita_perdida, dias_sem_estimativa } = props.visao.ruptura.ultimos_90_dias
  const titulo = 'Receita perdida estimada nos últimos 90 dias'
  const botao = { texto: 'Ver faltas', destino: '/ruptura' }
  if (perdaIncalculavel({ receita_perdida, dias_sem_estimativa })) {
    return { titulo, valor: SEM_CALCULO, frase: 'Houve falta de produto sem dados para estimar.', botao }
  }
  if (receita_perdida === 0) return { titulo, frase: 'Nenhuma receita perdida estimada.' }
  return {
    titulo,
    valor: formatarReais(receita_perdida),
    frase: 'Receita que deixou de entrar por falta de produto.',
    botao,
  }
}

const linhas = computed(() => [compras(), parados(), faltas()])
</script>

<template>
  <section aria-labelledby="titulo-fazer">
    <h2 id="titulo-fazer">O que fazer agora</h2>
    <ul>
      <li v-for="linha in linhas" :key="linha.titulo" class="cartao">
        <div class="texto">
          <h3>{{ linha.titulo }}</h3>
          <p v-if="linha.valor" class="valor">{{ linha.valor }}</p>
          <p>{{ linha.frase }}</p>
        </div>
        <RouterLink
          v-if="linha.botao"
          :class="['botao', { secundario: !linha.botao.principal }]"
          :to="linha.botao.destino"
        >
          {{ linha.botao.texto }}
        </RouterLink>
      </li>
    </ul>
  </section>
</template>

<style scoped>
ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}

.texto {
  flex: 1 1 14rem;
  min-width: 0;
}

h3,
p {
  margin: 0;
}

.valor {
  font-size: 1.25rem;
  font-weight: 700;
}
</style>
