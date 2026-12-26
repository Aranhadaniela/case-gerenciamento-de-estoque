<!-- Os dois períodos da API. O ativo é informado ao leitor de tela por aria-pressed. -->
<script setup lang="ts">
import type { Periodo } from '@/api/sku'

defineProps<{ periodo: Periodo; rotulo: string }>()
defineEmits<{ escolher: [periodo: Periodo] }>()

const PERIODOS: [Periodo, string][] = [
  ['90d', 'Últimos 90 dias'],
  ['historico', 'Todo o histórico'],
]
</script>

<template>
  <div class="botoes" role="group" :aria-label="rotulo">
    <button
      v-for="[id, nome] in PERIODOS"
      :key="id"
      type="button"
      :class="{ secundario: periodo !== id }"
      :aria-pressed="periodo === id"
      @click="$emit('escolher', id)"
    >
      {{ nome }}
    </button>
  </div>
</template>

<style scoped>
/* O escolhido é escuro: o rosa fica para a ação principal de cada tela. */
button[aria-pressed='true'] {
  border-color: var(--cor-menu);
  background: var(--cor-menu);
  color: #fff;
}

/* Em telas estreitas os dois cabem lado a lado. */
@media (max-width: 30rem) {
  .botoes {
    flex-wrap: nowrap;
    gap: 0.5rem;
  }

  button {
    padding-inline: 0.75rem;
  }
}
</style>
