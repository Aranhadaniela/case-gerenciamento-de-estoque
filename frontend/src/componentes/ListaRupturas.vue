<!-- Os produtos em falta, na ordem da API, 50 por vez. -->
<script setup lang="ts">
import { computed, nextTick, useTemplateRef } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { formatarNumero, formatarReais, SEM_CALCULO } from '@/composables/formatos'
import {
  avisoDeDias,
  perdaIncalculavel,
  textoDaCampanha,
  textoDasUnidades,
} from '@/composables/textosDaRuptura'
import type { ItemRuptura } from '@/tipos/api'

const POR_VEZ = 50

const props = defineProps<{ itens: ItemRuptura[] }>()
const limite = defineModel<number>('limite', { required: true })

const rota = useRoute()
const visiveis = computed(() => props.itens.slice(0, limite.value))
const corpo = useTemplateRef('corpo')

// A ficha recebe o que é preciso para voltar ao mesmo período e à mesma quantidade de linhas.
const paraFicha = computed(() => {
  const { periodo, ...linhas } = rota.query
  // `periodo` é o do gráfico da ficha, que abre no mesmo; `periodo_de_origem` é o da volta.
  return { ...linhas, de: 'ruptura', ...(periodo ? { periodo, periodo_de_origem: periodo } : {}) }
})

async function mostrarMais() {
  const primeiraNova = limite.value
  limite.value += POR_VEZ
  await nextTick()
  corpo.value?.querySelectorAll<HTMLElement>('tr')[primeiraNova]?.focus()
}
</script>

<template>
  <div class="lista-tabela">
    <!-- Os papéis são repetidos porque o CSS em blocos tira o sentido de tabela em alguns leitores. -->
    <table role="table" aria-label="Produtos que ficaram em falta">
      <thead role="rowgroup">
        <tr role="row">
          <th role="columnheader" scope="col">Produto</th>
          <th role="columnheader" scope="col" class="numero">Dias em falta</th>
          <th role="columnheader" scope="col" class="numero">Unidades não vendidas</th>
          <th role="columnheader" scope="col" class="numero">Receita perdida (estimativa)</th>
        </tr>
      </thead>
      <tbody ref="corpo" role="rowgroup">
        <tr v-for="item in visiveis" :key="item.sku" role="row" tabindex="-1">
          <td role="cell" class="produto">
            <RouterLink
              class="descricao"
              :to="{ name: 'ficha', params: { sku: item.sku }, query: paraFicha }"
            >
              {{ item.descricao }}
            </RouterLink>
            <span class="codigo">{{ item.sku }} · Fornecedor {{ item.fornecedor }}</span>
            <span v-if="avisoDeDias(item)" class="alerta">{{ avisoDeDias(item) }}.</span>
            <span v-if="item.dias_em_campanha" class="alerta">
              {{ textoDaCampanha(item.dias_em_campanha) }}
            </span>
            <span v-if="item.margem_unitaria_negativa" class="alerta">
              Este produto é vendido abaixo do custo.
            </span>
          </td>
          <td role="cell" data-rotulo="Dias em falta" class="numero">
            {{ formatarNumero(item.dias_ruptura) }}
          </td>
          <td role="cell" data-rotulo="Unidades não vendidas" class="numero">
            {{ perdaIncalculavel(item) ? SEM_CALCULO : textoDasUnidades(item.unidades_perdidas) }}
          </td>
          <td role="cell" data-rotulo="Receita perdida (estimativa)" class="numero">
            {{ perdaIncalculavel(item) ? SEM_CALCULO : formatarReais(item.receita_perdida) }}
          </td>
        </tr>
      </tbody>
    </table>
    <button v-if="itens.length > limite" type="button" class="secundario mais" @click="mostrarMais">
      Mostrar mais
    </button>
  </div>
</template>
