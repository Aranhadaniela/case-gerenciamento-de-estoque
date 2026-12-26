<!-- Os três passos até o primeiro resultado. Some quando há dados e parâmetros. -->
<script setup lang="ts">
import { computed } from 'vue'
import { useSituacao } from '@/composables/useSituacao'

const props = defineProps<{ atual: 1 | 2 }>()
const { situacao } = useSituacao()

const passos = computed(() => {
  const s = situacao.value
  if (!s || (s.tem_dados && s.tem_parametros)) return []
  return (
    [
      ['Arquivos', s.tem_dados],
      ['Parâmetros', s.tem_parametros],
      ['Ver resultados', false],
    ] as const
  ).map(([nome, feito], i) => {
    const aqui = props.atual === i + 1
    return { numero: i + 1, nome, aqui, estado: aqui ? 'você está aqui' : feito ? 'feito' : 'falta' }
  })
})
</script>

<template>
  <ol v-if="passos.length" aria-label="Primeiros passos">
    <li v-for="p in passos" :key="p.numero" :class="{ aqui: p.aqui }" :aria-current="p.aqui ? 'step' : undefined">
      <strong>{{ p.numero }} {{ p.nome }}</strong>
      <span>{{ p.estado }}</span>
    </li>
  </ol>
</template>

<style scoped>
ol {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin: 0 0 1rem;
  padding: 0;
  list-style: none;
}

li {
  display: flex;
  flex: 1 1 8rem;
  flex-direction: column;
  padding: 0.4rem 0.75rem;
  border: 1px solid var(--cor-borda);
  border-radius: 12px;
  background: var(--cor-cartao);
  font-size: 0.875rem;
}

li.aqui {
  border: 2px solid var(--cor-texto);
}
</style>
