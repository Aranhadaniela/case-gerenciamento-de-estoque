<!-- As três decisões e a receita perdida. Sem compra ou parado a tratar, o cartão diz isso e não tem botão. -->
<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import AjudaTermo from './AjudaTermo.vue'
import { formatarNumero, formatarReais, SEM_CALCULO } from '@/composables/formatos'
import { perdaIncalculavel } from '@/composables/textosDaRuptura'
import type { VisaoGeral } from '@/tipos/api'

const props = defineProps<{ visao: VisaoGeral }>()

interface Linha {
  titulo: string
  valor?: string
  frase: string
  botoes?: { texto: string; destino: string; principal?: boolean }[]
}

function compras(): Linha {
  const agora = props.visao.compras.agora
  const { sugestoes, valor, chegam_depois_da_falta: atrasados, ja_aprovadas: feitas } = agora
  const titulo = 'O que comprar agora'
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
    botoes: [
      { texto: 'Ver compras', destino: '/compras', principal: true },
      { texto: 'Preparar pedidos com IA', destino: '/preparar-pedidos' },
    ],
  }
}

function parados(): Linha {
  const { para_decidir: quantos, skus_parados, capital_para_decidir } = props.visao.estoque_parado
  const titulo = 'O que fazer com o estoque parado'
  if (skus_parados === 0) return { titulo, frase: 'Nenhum produto parado.' }
  if (quantos === 0) return { titulo, frase: 'Todos os produtos parados já têm decisão.' }
  return {
    titulo,
    valor: formatarReais(capital_para_decidir),
    frase:
      quantos === 1
        ? '1 produto esperando decisão.'
        : `${formatarNumero(quantos)} produtos esperando decisão.`,
    botoes: [{ texto: 'Ver produtos', destino: '/estoque-parado' }],
  }
}

const nivel: Linha = {
  titulo: 'Qual nível de serviço adotar',
  frase: 'Mais proteção contra falta exige mais estoque.',
  botoes: [{ texto: 'Comparar níveis', destino: '/simulador' }],
}

const linhas = computed(() => [compras(), parados(), nivel])

// Sem dados para estimar não é zero.
const faltas = computed(() => {
  const d = props.visao.ruptura.ultimos_90_dias
  const inicio = 'Receita perdida por falta de estoque (ruptura) em 90 dias:'
  if (perdaIncalculavel(d)) {
    return { frase: `${inicio} ${SEM_CALCULO}. Houve falta de produto sem dados para estimar.`, ver: true }
  }
  if (d.receita_perdida === 0) return { frase: `${inicio} nenhuma estimada.`, ver: false }
  return { frase: `${inicio} ${formatarReais(d.receita_perdida)}`, ver: true }
})
</script>

<template>
  <section aria-labelledby="titulo-fazer">
    <h2 id="titulo-fazer">Três decisões</h2>
    <p>O app sugere. Quem decide é você.</p>
    <ol>
      <li v-for="(linha, i) in linhas" :key="linha.titulo" class="cartao">
        <div class="texto">
          <AjudaTermo v-if="linha === nivel" termo="nivel">
            <h3>{{ i + 1 }}. {{ linha.titulo }}</h3>
          </AjudaTermo>
          <h3 v-else>{{ i + 1 }}. {{ linha.titulo }}</h3>
          <p v-if="linha.valor" class="valor">{{ linha.valor }}</p>
          <p>{{ linha.frase }}</p>
        </div>
        <div v-if="linha.botoes" class="acoes">
          <RouterLink
            v-for="botao in linha.botoes"
            :key="botao.destino"
            :class="['botao', { secundario: !botao.principal }]"
            :to="botao.destino"
          >
            {{ botao.texto }}
          </RouterLink>
        </div>
      </li>
    </ol>
    <AjudaTermo termo="ruptura">
      <div>
        <p>{{ faltas.frase }}</p>
        <RouterLink v-if="faltas.ver" to="/ruptura">Ver faltas</RouterLink>
      </div>
    </AjudaTermo>
  </section>
</template>

<style scoped>
ol {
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
li p {
  margin: 0;
}

.acoes {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.valor {
  font-size: 1.25rem;
  font-weight: 700;
}
</style>
