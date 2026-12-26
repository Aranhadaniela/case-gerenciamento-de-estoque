<!-- Quanto está parado e em quê. Os reais vêm da API; aqui só se calculam porcentagem e largura. -->
<script setup lang="ts">
import { computed } from 'vue'
import AjudaTermo from './AjudaTermo.vue'
import {
  formatarNumero,
  formatarParte,
  formatarReais,
  formatarReaisAbreviado,
  SEM_CALCULO,
} from '@/composables/formatos'
import { textoDoExcedente } from '@/composables/textosDoEstoqueParado'
import type { VisaoGeral } from '@/tipos/api'

const props = defineProps<{
  capital: VisaoGeral['capital_em_estoque']
  parado: number | null
  excedente: number | null
}>()

type Codigo = VisaoGeral['capital_em_estoque']['partes'][number]['codigo']

// Na ordem em que aparecem. Não avaliado fica por último e separado.
const PARTES: Record<Codigo, string> = {
  giro_normal: 'Vendendo normalmente',
  cobertura_acima_do_limite: 'Estoque para muitos dias',
  sem_venda_90_dias: 'Sem venda recente',
  descontinuado_com_estoque: 'Descontinuado',
  nao_avaliado: 'Sem dados para avaliar',
}

const total = computed<number | null>(() => props.capital.total)
const temEstoque = computed(() => total.value !== null && total.value > 0)

const partes = computed(() =>
  (Object.keys(PARTES) as Codigo[]).flatMap((codigo) => {
    const parte = props.capital.partes.find((p) => p.codigo === codigo)
    if (!parte) return []
    // Sem item e sem valor, não há o que dizer. Com item valendo zero, a linha fica.
    if (codigo === 'nao_avaliado' && parte.skus === 0 && parte.capital === 0) return []
    const valor: number | null = parte.capital
    const peso = valor !== null && temEstoque.value ? Math.max(valor / total.value!, 0) * 100 : 0
    const porcento =
      valor !== null && temEstoque.value ? formatarParte(valor, total.value!) : SEM_CALCULO
    return [{ codigo, nome: PARTES[codigo], valor, peso, porcento }]
  }),
)
// Sem todos os valores, uma barra enganaria.
const comBarra = computed(() => temEstoque.value && partes.value.every((p) => p.valor !== null))
const novos = computed(() => props.capital.itens_novos)
const semLeitura = computed(() => props.capital.skus_sem_leitura)
</script>

<template>
  <section class="cartao" aria-labelledby="titulo-capital">
    <AjudaTermo termo="capital">
      <h2 id="titulo-capital">Capital em produtos parados</h2>
    </AjudaTermo>

    <p v-if="total === 0" class="destaque">Não há estoque.</p>
    <template v-else-if="total === null || parado === null">
      <p class="destaque">Capital parado: {{ formatarReais(parado) }}</p>
      <template v-if="parado !== null && parado > 0">
        <p>
          É o valor total desses produtos, a preço de custo.
          {{ textoDoExcedente(excedente) }}
        </p>
        <p>Não é dinheiro garantido: depende do preço de venda.</p>
      </template>
      <p>Total em estoque: {{ formatarReais(total) }}</p>
    </template>
    <template v-else>
      <p v-if="parado === 0" class="destaque">
        Nada parado nos {{ formatarReaisAbreviado(total) }} em estoque.
      </p>
      <p v-else class="destaque">
        {{ formatarReaisAbreviado(parado) }} parados, ou {{ formatarParte(parado, total) }} dos
        {{ formatarReaisAbreviado(total) }} em estoque
      </p>
      <template v-if="parado > 0">
        <p>
          É o valor total desses produtos, a preço de custo.
          {{ textoDoExcedente(excedente) }}
        </p>
        <p>Não é dinheiro garantido: depende do preço de venda.</p>
      </template>
      <p class="exato">
        Valores exatos: {{ formatarReais(parado) }} parados de {{ formatarReais(total) }} em estoque.
      </p>
    </template>

    <p v-if="semLeitura > 0">
      {{
        semLeitura === 1
          ? '1 produto está sem leitura de estoque na data mais recente e ficou fora desta conta.'
          : `${formatarNumero(semLeitura)} produtos estão sem leitura de estoque na data mais recente e ficaram fora desta conta.`
      }}
    </p>

    <template v-if="temEstoque">
      <!-- A legenda diz o mesmo em texto: a barra é só para os olhos. -->
      <div v-if="comBarra" class="barra" aria-hidden="true">
        <template v-for="parte in partes" :key="parte.codigo">
          <span
            v-if="parte.peso > 0"
            :class="['trecho', parte.codigo]"
            :style="{ flexGrow: parte.peso }"
          />
        </template>
      </div>

      <ul class="legenda" aria-label="Partes do estoque">
        <li v-for="parte in partes" :key="parte.codigo" :class="{ separado: parte.codigo === 'nao_avaliado' }">
          <span :class="['cor', parte.codigo]" aria-hidden="true" />
          <span class="nome">{{ parte.nome }}</span>
          <span class="valor">{{ formatarReais(parte.valor) }}</span>
          <span class="porcento">{{ parte.porcento }}</span>
          <span v-if="parte.codigo === 'nao_avaliado'" class="nota">Não conta como parado.</span>
        </li>
      </ul>

      <p v-if="novos.skus > 0" class="novos">
        {{ novos.skus === 1 ? '1 produto novo' : `${formatarNumero(novos.skus)} produtos novos` }}, já
        {{ novos.skus === 1 ? 'contado' : 'contados' }} nas partes acima:
        {{ formatarReais(novos.capital) }}.
      </p>
    </template>
  </section>
</template>

<style scoped>
h2 {
  margin-top: 0;
}

.destaque {
  margin: 0;
  font-size: 1.5rem;
  font-weight: 700;
  line-height: 1.3;
}

.exato,
.novos,
.nota {
  font-size: 0.875rem;
}

.barra {
  display: flex;
  gap: 2px;
  height: 1.75rem;
  margin-block: 1rem;
}

.trecho {
  flex-basis: 0;
  min-width: 3px; /* uma parte muito pequena continua visível */
}

.trecho.nao_avaliado {
  margin-left: 0.75rem;
}

.giro_normal {
  background: #d3d6da;
}

.cobertura_acima_do_limite {
  background: #2659a5;
}

.sem_venda_90_dias {
  background: #d7d900;
}

.descontinuado_com_estoque {
  background: #c9126f;
}

.nao_avaliado {
  border: 1px solid #767676;
  background: #fff;
}

/* Uma grade só, para valores e porcentagens ficarem em colunas, alinhados à direita. */
.legenda {
  display: grid;
  grid-template-columns: auto auto auto auto;
  justify-content: start;
  column-gap: 0.75rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  display: grid;
  grid-column: 1 / -1;
  grid-template-columns: subgrid;
  align-items: baseline;
  padding-block: 0.2rem;
}

.valor,
.porcento {
  text-align: right;
}

.nota {
  grid-column: 2 / -1;
}

.separado {
  margin-top: 0.5rem;
  padding-top: 0.5rem;
  border-top: 1px solid var(--cor-borda);
}

.cor {
  width: 0.875rem;
  height: 0.875rem;
}

.nome {
  font-weight: 500;
}

section {
  container-type: inline-size;
}

/* Estreito: o nome numa linha e os números na de baixo, ainda em colunas. */
@container (max-width: 30rem) {
  .legenda {
    grid-template-columns: auto minmax(0, 1fr) auto;
  }

  .nome {
    grid-column: 2 / -1;
  }

  .valor {
    grid-column: 2;
  }
}
</style>
