<!-- Para quem ainda não tem dados: para que serve o app e os dois caminhos. -->
<script setup lang="ts">
defineProps<{ explorando: boolean; ocupado: boolean }>()
defineEmits<{ explorar: []; importar: [] }>()
</script>

<template>
  <p>
    Este app ajuda a decidir o que comprar e o que fazer com o estoque parado, sem estourar o
    orçamento.
  </p>
  <ul class="caminhos">
    <li class="cartao">
      <button type="button" :disabled="ocupado" aria-describedby="sobre-demonstracao" @click="$emit('explorar')">
        Explorar demonstração
      </button>
      <p id="sobre-demonstracao">Dados fictícios, já preenchidos. Nada seu é pedido.</p>
    </li>
    <li class="cartao">
      <button type="button" class="secundario" aria-describedby="sobre-importacao" @click="$emit('importar')">
        Importar meus dados
      </button>
      <p id="sobre-importacao">Envie os seus 5 arquivos CSV.</p>
    </li>
  </ul>
  <div role="status">
    <p v-if="explorando">Preparando a demonstração... Isso pode levar alguns segundos.</p>
  </div>
</template>

<style scoped>
.caminhos {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.caminhos li {
  flex: 1 1 15rem;
  margin: 0;
}

.caminhos p {
  margin-bottom: 0;
}
</style>
