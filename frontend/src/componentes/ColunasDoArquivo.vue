<!-- O que é cada arquivo e, recolhidas, as colunas que ele precisa ter. -->
<script setup lang="ts">
import { computed } from 'vue'
import { ARQUIVOS } from '@/api/dados'

const props = defineProps<{ nome: string }>()
const arquivo = computed(() => ARQUIVOS.find((a) => a.nome === props.nome))
</script>

<template>
  <div v-if="arquivo" class="sobre">
    <p>{{ arquivo.descricao }}</p>
    <details>
      <summary>Ver colunas</summary>
      <p>{{ arquivo.colunas }}</p>
    </details>
  </div>
</template>

<style scoped>
.sobre {
  flex-basis: 100%;
  font-size: 0.875rem;
  overflow-wrap: anywhere;
}

p {
  margin: 0;
}

summary {
  width: fit-content;
  cursor: pointer;
  color: var(--cor-link);
}
</style>
