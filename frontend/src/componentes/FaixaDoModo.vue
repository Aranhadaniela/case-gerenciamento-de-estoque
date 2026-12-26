<!-- Em todas as telas: se os dados são os fictícios, ou se os parâmetros ainda são os da demonstração. -->
<script setup lang="ts">
import { RouterLink } from 'vue-router'
import { useSituacao } from '@/composables/useSituacao'

const { situacao } = useSituacao()
</script>

<template>
  <p v-if="situacao?.demonstracao" class="faixa">
    <strong>Modo demonstração: dados fictícios</strong>
    <RouterLink :to="{ path: '/arquivos', query: { importar: '1' } }">Importar meus dados</RouterLink>
  </p>
  <p v-else-if="situacao?.parametros_de_exemplo" class="faixa">
    <strong>Os parâmetros ainda são os de exemplo. Confira antes de decidir.</strong>
    <RouterLink to="/parametros">Conferir parâmetros</RouterLink>
  </p>
</template>

<style scoped>
.faixa {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 0.25rem 1rem;
  margin: 0 0 1rem;
  padding: 0.6rem 1rem;
  border-radius: 12px;
  background: var(--cor-aviso-fundo);
  color: var(--cor-aviso-texto);
}
</style>
