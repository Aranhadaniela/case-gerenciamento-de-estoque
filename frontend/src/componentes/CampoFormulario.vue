<script setup lang="ts">
import { computed, useId } from 'vue'

const props = defineProps<{
  rotulo: string
  tipo?: 'text' | 'date'
  numero?: boolean
  unidade?: string
  ajuda?: string
  erro?: string
  min?: string
  max?: string
}>()

// defineModel: o v-model de quem usa este componente.
const valor = defineModel<string>({ required: true })
const emit = defineEmits<{ digitar: []; sair: [] }>()

// Dinheiro se escreve com o símbolo na frente; as outras unidades, depois.
const antes = computed(() => props.unidade === 'R$')

const id = useId()
const descricao = computed(() =>
  [props.unidade && `${id}-unidade`, props.ajuda && `${id}-ajuda`, props.erro && `${id}-erro`]
    .filter(Boolean)
    .join(' '),
)
</script>

<template>
  <div class="campo">
    <label :for="id">{{ rotulo }}</label>
    <div class="linha">
      <span v-if="unidade && antes" class="unidade" :id="`${id}-unidade`">{{ unidade }}</span>
      <input
        :id="id"
        v-model="valor"
        :type="tipo ?? 'text'"
        :inputmode="numero ? 'decimal' : undefined"
        :min="min"
        :max="max"
        autocomplete="off"
        :aria-invalid="erro ? 'true' : undefined"
        :aria-describedby="descricao || undefined"
        @input="emit('digitar')"
        @blur="emit('sair')"
      />
      <span v-if="unidade && !antes" class="unidade" :id="`${id}-unidade`">{{ unidade }}</span>
    </div>
    <p v-if="ajuda" :id="`${id}-ajuda`" class="ajuda">{{ ajuda }}</p>
    <p v-if="erro" :id="`${id}-erro`" class="erro"><strong>Erro:</strong> {{ erro }}</p>
  </div>
</template>

<style scoped>
.campo {
  min-width: 0;
}

label {
  display: block;
  font-weight: 500;
}

.linha {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

input {
  width: 100%;
  max-width: 14rem;
  min-width: 0;
  padding: 0.45rem 0.6rem;
  border: 1px solid #767676;
  border-radius: 8px;
  background: #fff;
  color: inherit;
  font: inherit;
}

.unidade {
  white-space: nowrap;
}

input[aria-invalid='true'] {
  border: 2px solid var(--cor-principal);
}

p {
  margin: 0.25rem 0 0;
  font-size: 0.8125rem;
}

.erro {
  color: #9a0d55;
}
</style>
