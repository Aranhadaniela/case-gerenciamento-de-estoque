<!-- As compras sugeridas para o produto, uma por linha. Em espaço estreito, cada uma vira um bloco. -->
<script setup lang="ts">
import { computed, nextTick, ref, useTemplateRef } from 'vue'
import { formatarData, formatarReais } from '@/composables/formatos'
import { porData } from '@/composables/textosDaFicha'
import {
  GRUPOS,
  textoDaQuantidade,
  textoDoAlerta,
  textoDoMotivo,
} from '@/composables/textosDeCompras'
import type { DetalheSku } from '@/tipos/api'

const PRIMEIRAS = 3

const props = defineProps<{ sugestoes: DetalheSku['sugestoes_compra']; descontinuado: boolean }>()

const todas = ref(false)
const ordenadas = computed(() => porData(props.sugestoes))
const visiveis = computed(() =>
  todas.value ? ordenadas.value : ordenadas.value.slice(0, PRIMEIRAS),
)
const corpo = useTemplateRef('corpo')

/** "Fora do orçamento: depende da compra anterior" */
function situacao({ grupo, motivo_orcamento: motivo }: DetalheSku['sugestoes_compra'][number]) {
  const nome = GRUPOS.find((g) => g.id === grupo)?.nome ?? 'Outro grupo'
  if (!motivo) return nome
  const texto = textoDoMotivo(motivo)
  return `${nome}: ${texto.charAt(0).toLowerCase()}${texto.slice(1)}`
}

async function mostrarTodas() {
  todas.value = true
  await nextTick()
  corpo.value?.querySelectorAll<HTMLElement>('tr')[PRIMEIRAS]?.focus()
}
</script>

<template>
  <section aria-labelledby="titulo-sugestoes">
    <h2 id="titulo-sugestoes">Sugestões de compra</h2>
    <p v-if="!sugestoes.length" class="cartao">
      Nenhuma sugestão de compra para este produto.
      <template v-if="descontinuado">Produto descontinuado não recebe sugestão.</template>
    </p>
    <div v-else class="lista-tabela">
      <!-- Os papéis são repetidos porque o CSS em blocos tira o sentido de tabela em alguns leitores. -->
      <table role="table" aria-label="Sugestões de compra">
        <thead role="rowgroup">
          <tr role="row">
            <th role="columnheader" scope="col">Pedir até</th>
            <th role="columnheader" scope="col">Chegada prevista</th>
            <th role="columnheader" scope="col" class="numero">Quantidade</th>
            <th role="columnheader" scope="col" class="numero">Valor</th>
            <th role="columnheader" scope="col">Situação</th>
          </tr>
        </thead>
        <tbody ref="corpo" role="rowgroup">
          <tr v-for="(s, i) in visiveis" :key="`${s.data_limite}|${i}`" role="row" tabindex="-1">
            <td role="cell" data-rotulo="Pedir até">{{ formatarData(s.data_limite) }}</td>
            <td role="cell" data-rotulo="Chegada prevista">
              {{ formatarData(s.chegada_prevista) }}
            </td>
            <td role="cell" data-rotulo="Quantidade" class="numero">
              {{ textoDaQuantidade(s.quantidade_unidades, s.caixas) }}
            </td>
            <td role="cell" data-rotulo="Valor" class="numero">{{ formatarReais(s.valor) }}</td>
            <td role="cell" class="situacao">
              {{ situacao(s) }}
              <span v-if="s.ja_aprovada" class="ja-aprovada">Já aprovada</span>
              <!-- Um alerta com o mesmo código do motivo diria a mesma frase duas vezes. -->
              <span
                v-for="alerta in s.alertas.filter((a) => a !== s.motivo_orcamento)"
                :key="alerta"
                class="alerta"
              >
                {{ textoDoAlerta(alerta, s.data_estoque_acaba) }}
              </span>
            </td>
          </tr>
        </tbody>
      </table>
      <button
        v-if="!todas && sugestoes.length > PRIMEIRAS"
        type="button"
        class="secundario mais"
        @click="mostrarTodas"
      >
        Mostrar todas ({{ sugestoes.length }})
      </button>
    </div>
  </section>
</template>

<style scoped>
.situacao .alerta {
  display: block;
}
</style>
