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
      <ul v-if="arquivo.formatos.length" :aria-label="`Formatos de ${arquivo.nome}`">
        <li v-for="formato in arquivo.formatos" :key="formato">{{ formato }}</li>
      </ul>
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

ul {
  margin: 0.25rem 0 0;
  padding-left: 1.25rem;
}

summary {
  width: fit-content;
  cursor: pointer;
  color: var(--cor-link);
}
</style>
