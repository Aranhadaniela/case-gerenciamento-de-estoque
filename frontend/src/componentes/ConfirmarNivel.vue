<!-- Pergunta, na própria página, antes de gravar. Quem grava é a tela. -->
<script setup lang="ts">
import { onMounted, useTemplateRef } from 'vue'
import { RouterLink } from 'vue-router'
import { nomeDosNiveis } from '@/composables/textosDoSimulador'
import type { FalhaAoGravar } from '@/composables/useAplicarNivel'
import type { NiveisServico } from '@/tipos/api'

defineProps<{
  atuais: NiveisServico
  novos: NiveisServico
  enviando: boolean
  falha: FalhaAoGravar | null
}>()
defineEmits<{ confirmar: []; cancelar: [] }>()

const titulo = useTemplateRef('titulo')
onMounted(() => titulo.value?.focus())
</script>

<template>
  <section
    class="cartao"
    aria-labelledby="titulo-confirmar"
    @keydown.esc="enviando || $emit('cancelar')"
  >
    <h2 id="titulo-confirmar" ref="titulo" tabindex="-1">Usar este nível?</h2>
    <dl class="dados">
      <div><dt>Níveis atuais</dt><dd>{{ nomeDosNiveis(atuais) }}</dd></div>
      <div><dt>Novos níveis</dt><dd>{{ nomeDosNiveis(novos) }}</dd></div>
    </dl>
    <p>Compras e as outras análises serão recalculadas.</p>

    <div v-if="falha" class="aviso" role="alert">
      <p>
        <strong>
          {{ falha.incerto ? 'Não deu para confirmar se o nível foi salvo.' : 'O nível não foi salvo.' }}
        </strong>
        {{ falha.erro.message }}
      </p>
      <p v-if="falha.incerto || [409, 422].includes(falha.erro.status)">
        <RouterLink to="/parametros">Conferir em Parâmetros</RouterLink>
      </p>
    </div>

    <div class="botoes">
      <button type="button" :disabled="enviando" @click="$emit('confirmar')">
        {{ enviando ? 'Salvando...' : 'Confirmar' }}
      </button>
      <button type="button" class="secundario" :disabled="enviando" @click="$emit('cancelar')">
        Cancelar
      </button>
    </div>
  </section>
</template>

<style scoped>
h2 {
  margin-top: 0;
}
</style>
