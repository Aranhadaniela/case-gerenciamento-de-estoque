<!-- Quanto está parado e em quê. Os reais vêm da API; aqui só se calculam porcentagem e largura. -->
<script setup lang="ts">
import { computed } from 'vue'
import {
  formatarNumero,
  formatarParte,
  formatarReais,
  formatarReaisAbreviado,
  SEM_CALCULO,
} from '@/composables/formatos'
import type { VisaoGeral } from '@/tipos/api'

const props = defineProps<{
  capital: VisaoGeral['capital_em_estoque']
  parado: number | null
}>()

type Codigo = VisaoGeral['capital_em_estoque']['partes'][number]['codigo']

// Na ordem em que aparecem. Não avaliado fica por último e separado.
const PARTES: Record<Codigo, string> = {
  giro_normal: 'Giro normal',
  cobertura_acima_do_limite: 'Cobertura alta',
  sem_venda_90_dias: 'Sem venda recente',
  descontinuado_com_estoque: 'Descontinuado',
  nao_avaliado: 'Não avaliado',
}

const total = computed<number | null>(() => props.capital.total)
const temEstoque = computed(() => total.value !== null && total.value > 0)

const partes = computed(() =>
  (Object.keys(PARTES) as Codigo[]).flatMap((codigo) => {
    const parte = props.capital.partes.find((p) => p.codigo === codigo)
    if (!parte) return []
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
</script>

<template>
  <section class="cartao" aria-labelledby="titulo-capital">
    <h2 id="titulo-capital">Capital parado</h2>

    <p v-if="total === 0" class="destaque">Não há estoque.</p>
    <template v-else-if="total === null || parado === null">
      <p class="destaque">Capital parado: {{ formatarReais(parado) }}</p>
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
      <p class="exato">
        Valores exatos: {{ formatarReais(parado) }} parados de {{ formatarReais(total) }} em estoque.
      </p>
    </template>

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
          <span class="texto">
            <span class="nome">{{ parte.nome }}</span>
            <!-- Valor e porcentagem mudam de linha juntos, alinhados sob o nome. -->
            <span class="numeros">
              <span>{{ formatarReais(parte.valor) }}</span>
              <span>{{ parte.porcento }}</span>
            </span>
            <span v-if="parte.codigo === 'nao_avaliado'" class="nota">Não conta como parado.</span>
          </span>
        </li>
      </ul>

      <p v-if="novos.skus > 0" class="novos">
        {{ novos.skus === 1 ? '1 item novo' : `${formatarNumero(novos.skus)} itens novos` }}, já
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

.legenda {
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  display: flex;
  align-items: baseline;
  gap: 0.75rem;
  padding-block: 0.2rem;
}

.texto,
.numeros {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  column-gap: 0.75rem;
}

.texto {
  min-width: 0;
}

.separado {
  margin-top: 0.5rem;
  padding-top: 0.5rem;
  border-top: 1px solid var(--cor-borda);
}

.cor {
  flex: none;
  width: 0.875rem;
  height: 0.875rem;
}

.nome {
  font-weight: 500;
}
</style>
