<!-- Botão "?" ao lado de um termo: o texto abre ali mesmo. Esc fecha. -->
<script lang="ts">
const TERMOS = {
  ruptura: ['ruptura', 'O produto zerou e não pôde ser vendido.'],
  nivel: ['nível de serviço', 'Chance de não faltar produto até a próxima entrega.'],
  capital: [
    'capital parado',
    'Dinheiro em produtos descontinuados, sem venda há 90 dias ou com estoque demais.',
  ],
  abc: ['classe ABC', 'Separa os produtos pela receita: A fatura mais, C menos.'],
  seguranca: ['estoque de segurança', 'Reserva para atraso do fornecedor ou venda acima do normal.'],
} as const
</script>

<script setup lang="ts">
import { ref, useId, useTemplateRef } from 'vue'

defineProps<{ termo: keyof typeof TERMOS }>()

const id = useId()
const aberta = ref(false)
const botao = useTemplateRef('botao')

function fechar(evento: Event) {
  if (!aberta.value) return
  evento.stopPropagation()
  aberta.value = false
  botao.value?.focus()
}
</script>

<template>
  <div class="com-ajuda" @keydown.esc="fechar">
    <slot />
    <button
      ref="botao"
      type="button"
      class="ajuda-botao"
      :aria-label="`O que é ${TERMOS[termo][0]}?`"
      :aria-expanded="aberta"
      :aria-controls="id"
      @click="aberta = !aberta"
    >
      ?
    </button>
    <p v-show="aberta" :id="id" class="ajuda-texto">{{ TERMOS[termo][1] }}</p>
  </div>
</template>

<style scoped>
.com-ajuda {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0 0.5rem;
}

.com-ajuda > :slotted(*) {
  margin-block: 0.25rem;
  min-width: 0;
  max-width: calc(100% - 2.5rem); /* sobra lugar para o "?" na mesma linha */
}

.ajuda-botao {
  flex: none;
  width: 2rem;
  height: 2rem;
  padding: 0;
  border-color: var(--cor-link);
  border-radius: 50%;
  background: transparent;
  color: var(--cor-link);
  font-size: 1rem;
  line-height: 1;
}

.ajuda-texto {
  flex-basis: 100%;
  margin: 0.25rem 0;
  padding: 0.5rem 0.75rem;
  border-radius: 8px;
  background: var(--cor-suave);
  font-size: 0.875rem;
  font-weight: 400;
}
</style>
