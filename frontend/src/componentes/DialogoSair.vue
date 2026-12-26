<!-- Confirmação dentro da página. Recebe o foco; ao sumir, devolve-o para onde estava. -->
<script setup lang="ts">
import { onMounted, onUnmounted, useId, useTemplateRef } from 'vue'

withDefaults(
  defineProps<{ titulo?: string; texto?: string; continuar?: string; sair?: string }>(),
  {
    titulo: 'Sair sem salvar?',
    texto: 'As mudanças nesta tela serão perdidas.',
    continuar: 'Continuar na tela',
    sair: 'Sair sem salvar',
  },
)
const emit = defineEmits<{ decidir: [sair: boolean] }>()

const id = useId()
const botao = useTemplateRef('botao')
let focoAnterior: HTMLElement | null = null
onMounted(() => {
  focoAnterior = document.activeElement as HTMLElement | null
  botao.value?.focus()
})
onUnmounted(() => {
  if (focoAnterior?.isConnected) focoAnterior.focus()
})
</script>

<template>
  <section
    class="cartao saida"
    role="alertdialog"
    :aria-labelledby="`${id}-titulo`"
    :aria-describedby="`${id}-texto`"
    @keydown.esc="emit('decidir', false)"
  >
    <h2 :id="`${id}-titulo`">{{ titulo }}</h2>
    <p :id="`${id}-texto`">{{ texto }}</p>
    <div class="botoes">
      <button ref="botao" type="button" @click="emit('decidir', false)">{{ continuar }}</button>
      <button type="button" class="secundario" @click="emit('decidir', true)">{{ sair }}</button>
    </div>
  </section>
</template>

<style scoped>
.saida {
  border: 2px solid var(--cor-texto);
}
</style>
