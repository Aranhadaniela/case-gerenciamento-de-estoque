<!-- Abas com a quantidade no nome. Setas, Home e End trocam de aba; Tab entra no conteúdo. -->
<script setup lang="ts" generic="A extends { id: string; nome: string; quantidade: number }">
import { nextTick, useTemplateRef } from 'vue'

const props = defineProps<{ abas: A[]; ativa: A['id']; rotulo: string }>()
// Quem usa decide se troca: pode haver algo a confirmar antes.
const emit = defineEmits<{ escolher: [id: A['id']] }>()
defineSlots<{ default(p: { aba: A }): unknown }>()

const barra = useTemplateRef('barra')

async function aoTeclar(evento: KeyboardEvent) {
  const atual = props.abas.findIndex((a) => a.id === props.ativa)
  const total = props.abas.length
  const destino: Record<string, number> = {
    ArrowRight: (atual + 1) % total,
    ArrowLeft: (atual - 1 + total) % total,
    Home: 0,
    End: total - 1,
  }
  const novo = destino[evento.key]
  if (novo === undefined) return
  evento.preventDefault()
  const id = props.abas[novo]!.id
  emit('escolher', id)
  await nextTick()
  if (props.ativa === id) barra.value?.querySelectorAll<HTMLElement>('[role="tab"]')[novo]?.focus()
}
</script>

<template>
  <div ref="barra" class="abas" role="tablist" :aria-label="rotulo" @keydown="aoTeclar">
    <button
      v-for="a in abas"
      :id="`aba-${a.id}`"
      :key="a.id"
      type="button"
      role="tab"
      :aria-selected="ativa === a.id"
      :aria-controls="`painel-${a.id}`"
      :tabindex="ativa === a.id ? 0 : -1"
      @click="emit('escolher', a.id)"
    >
      {{ a.nome }} ({{ a.quantidade }})
    </button>
  </div>

  <div
    v-for="a in abas"
    v-show="ativa === a.id"
    :id="`painel-${a.id}`"
    :key="a.id"
    role="tabpanel"
    :aria-labelledby="`aba-${a.id}`"
    tabindex="0"
  >
    <slot v-if="ativa === a.id" :aba="a" />
  </div>
</template>

<style scoped>
.abas {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem;
  border-bottom: 2px solid var(--cor-borda);
}

[role='tab'] {
  padding: 0.5rem 0.75rem;
  border: 0;
  border-bottom: 3px solid transparent;
  border-radius: 0;
  background: transparent;
  color: var(--cor-texto);
  font-weight: 500;
}

[role='tab'][aria-selected='true'] {
  border-bottom-color: var(--cor-principal);
  font-weight: 700;
}
</style>
