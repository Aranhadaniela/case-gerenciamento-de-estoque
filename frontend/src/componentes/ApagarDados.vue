<script setup lang="ts">
import { nextTick, ref, useTemplateRef } from 'vue'
import { useApagarEspaco } from '@/composables/useApagarEspaco'

const emit = defineEmits<{ apagado: [] }>()
const { apagando, mensagemDeErro, apagar } = useApagarEspaco()

const confirmando = ref(false)
const botaoAbrir = useTemplateRef('botaoAbrir')
const botaoCancelar = useTemplateRef('botaoCancelar')

async function abrir() {
  confirmando.value = true
  await nextTick()
  botaoCancelar.value?.focus()
}

async function cancelar() {
  confirmando.value = false
  mensagemDeErro.value = ''
  await nextTick()
  botaoAbrir.value?.focus()
}

async function confirmar() {
  if (await apagar()) emit('apagado')
}
</script>

<template>
  <button v-if="!confirmando" ref="botaoAbrir" type="button" class="discreto" @click="abrir">
    Apagar meus dados
  </button>

  <section v-else class="cartao" aria-labelledby="titulo-apagar">
    <h2 id="titulo-apagar">Apagar meus dados?</h2>
    <p>Arquivos, parâmetros, decisões e pedidos serão apagados. Não há como desfazer.</p>
    <p v-if="mensagemDeErro" class="aviso" role="alert"><strong>Erro:</strong> {{ mensagemDeErro }}</p>
    <div class="botoes">
      <button type="button" :disabled="apagando" @click="confirmar">
        {{ apagando ? 'Apagando...' : 'Sim, apagar tudo' }}
      </button>
      <button ref="botaoCancelar" type="button" class="secundario" :disabled="apagando" @click="cancelar">
        Cancelar
      </button>
    </div>
  </section>
</template>
