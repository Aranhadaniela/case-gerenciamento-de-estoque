<!-- Pergunta, na própria página, antes de gravar. Quem grava é a tela. -->
<script setup lang="ts">
import { computed, onMounted, useTemplateRef } from 'vue'
import { RouterLink } from 'vue-router'
import { efeitoDaTroca } from '@/composables/textosDoSimulador'
import type { FalhaAoGravar } from '@/composables/useAplicarNivel'
import type { Cenario } from '@/tipos/api'

const props = defineProps<{
  atual: Cenario
  novo: Cenario
  enviando: boolean
  falha: FalhaAoGravar | null
}>()
defineEmits<{ confirmar: []; cancelar: [] }>()

const linhas = computed(() => efeitoDaTroca(props.atual, props.novo))
const titulo = useTemplateRef('titulo')
onMounted(() => titulo.value?.focus())
</script>

<template>
  <section
    class="cartao"
    aria-labelledby="titulo-confirmar"
    @keydown.esc="enviando || $emit('cancelar')"
  >
    <h2 id="titulo-confirmar" ref="titulo" tabindex="-1">Usar este nível?</h2>
    <div class="lista-tabela">
      <!-- Os papéis são repetidos porque o CSS em blocos tira o sentido de tabela em alguns leitores. -->
      <table role="table" aria-label="Efeito da troca de nível">
        <thead role="rowgroup">
          <tr role="row">
            <th role="columnheader" scope="col">O que muda</th>
            <th role="columnheader" scope="col" class="numero">Atual</th>
            <th role="columnheader" scope="col" class="numero">Novo</th>
            <th role="columnheader" scope="col" class="numero">Diferença</th>
          </tr>
        </thead>
        <tbody role="rowgroup">
          <tr v-for="linha in linhas" :key="linha.rotulo" role="row">
            <th role="rowheader" scope="row">{{ linha.rotulo }}</th>
            <td role="cell" data-rotulo="Atual" class="numero">{{ linha.atual }}</td>
            <td role="cell" data-rotulo="Novo" class="numero">{{ linha.novo }}</td>
            <td role="cell" data-rotulo="Diferença" class="numero">{{ linha.diferenca }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p>
      O estoque de segurança é dinheiro parado em estoque; as compras são dinheiro a gastar nos
      próximos 90 dias.
    </p>
    <p>
      As compras serão recalculadas. Pedidos para revisar precisarão ser preparados de novo. Os já
      aprovados continuam guardados, mas deixam de contar como aprovados nas compras.
    </p>

    <div v-if="falha" class="aviso" role="alert">
      <p>
        <strong>
          {{ falha.incerto ? 'Não deu para confirmar se o nível foi salvo.' : 'O nível não foi salvo.' }}
        </strong>
        {{ falha.erro.message }}
      </p>
      <p v-if="falha.incerto || [409, 422].includes(falha.erro.status)">
        <RouterLink to="/parametros">Conferir em Parâmetros</RouterLink>
      </p>
    </div>

    <div class="botoes">
      <button type="button" :disabled="enviando" @click="$emit('confirmar')">
        {{ enviando ? 'Salvando...' : 'Aplicar e recalcular' }}
      </button>
      <button type="button" class="secundario" :disabled="enviando" @click="$emit('cancelar')">
        Cancelar
      </button>
    </div>
  </section>
</template>

<style scoped>
h2 {
  margin-top: 0;
}

tbody th {
  font-weight: 600;
}

/* Em blocos (ver base.css), o nome da linha vira o título do bloco. */
@container (max-width: 40rem) {
  .lista-tabela tbody th {
    display: block;
    padding: 0.2rem 0;
    border: 0;
  }
}
</style>
