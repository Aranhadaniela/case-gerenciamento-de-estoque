<!-- O texto do pedido, para a pessoa copiar e mandar. O app não envia nada. -->
<script setup lang="ts">
import { ref, useId, useTemplateRef } from 'vue'
import { buscarMensagem } from '@/api/agente'
import { comoErroApi } from '@/api/cliente'
import { textoAoDecidir } from '@/composables/textosDoAgente'

const props = defineProps<{ rascunho: number; fornecedor: string }>()

const id = useId()
const texto = ref<string | null>(null)
const erro = ref('')
const aviso = ref('')
const buscando = ref(false)
const caixa = useTemplateRef('caixa')

async function alternar() {
  aviso.value = ''
  erro.value = ''
  if (texto.value !== null) {
    texto.value = null
    return
  }
  if (buscando.value) return
  buscando.value = true
  try {
    texto.value = (await buscarMensagem(props.rascunho)).texto
  } catch (falha) {
    erro.value = textoAoDecidir(comoErroApi(falha))
  } finally {
    buscando.value = false
  }
}

async function copiar() {
  try {
    await navigator.clipboard.writeText(texto.value ?? '')
    aviso.value = 'Mensagem copiada.'
  } catch {
    // Sem permissão, ou fora de uma página segura: fica selecionado para copiar à mão.
    aviso.value = 'O navegador não deixou copiar. Selecione o texto e copie à mão (Ctrl+C).'
    caixa.value?.focus()
    caixa.value?.select()
  }
}
</script>

<template>
  <div>
    <!-- Os outros botões do pedido entram na mesma linha deste. -->
    <div class="botoes">
      <slot />
      <button
      type="button"
      class="secundario"
      :aria-expanded="texto !== null"
      :aria-label="`${texto === null ? 'Ver' : 'Esconder'} mensagem: ${fornecedor}`"
      @click="alternar"
    >
      {{ texto === null ? 'Ver mensagem' : 'Esconder mensagem' }}
      </button>
    </div>
    <p v-if="erro" class="aviso" role="alert">{{ erro }}</p>
    <template v-if="texto !== null">
      <p :id="`${id}-lembrete`">O app não envia nada: quem manda ao fornecedor é você.</p>
      <textarea
        ref="caixa"
        readonly
        :rows="Math.min(texto.split('\n').length + 1, 24)"
        :value="texto"
        :aria-label="`Mensagem para ${fornecedor}`"
        :aria-describedby="`${id}-lembrete`"
      />
      <button type="button" class="secundario" @click="copiar">Copiar mensagem</button>
    </template>
    <p role="status">{{ aviso }}</p>
  </div>
</template>

<style scoped>
textarea {
  display: block;
  box-sizing: border-box;
  width: 100%;
  margin-bottom: 0.5rem;
  padding: 0.5rem;
  border: 1px solid var(--cor-borda);
  border-radius: 8px;
  font: inherit;
  font-size: 0.875rem;
}
</style>
