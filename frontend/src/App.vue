<script setup lang="ts">
import { nextTick, onUnmounted, useTemplateRef, watch } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'
import AvisoErro from '@/componentes/AvisoErro.vue'
import FaixaDoModo from '@/componentes/FaixaDoModo.vue'
import MenuLateral from '@/componentes/MenuLateral.vue'
import { useSituacao } from '@/composables/useSituacao'
import { desvio } from '@/rotas'

const rota = useRoute()
const roteador = useRouter()
const { situacao, erro, carregando, atualizar } = useSituacao()
const conteudo = useTemplateRef('conteudo')

// Depois de "Tentar de novo" ou de apagar os dados, a tela atual pode deixar de valer.
watch(situacao, (valor) => {
  const destino = desvio(rota, valor)
  if (destino) void roteador.replace(destino)
})

// Ao trocar de tela, o foco vai para o conteúdo (menos na primeira abertura).
const pararDeFocar = roteador.afterEach(async (para, de, falha) => {
  if (falha || !de.matched.length || para.path === de.path) return
  await nextTick()
  conteudo.value?.focus()
})
onUnmounted(pararDeFocar)
</script>

<template>
  <div class="moldura">
    <MenuLateral />
    <main ref="conteudo" class="conteudo" tabindex="-1">
      <FaixaDoModo />
      <!-- Primeira abertura: a rota ainda está esperando a situação. -->
      <p v-if="!rota.matched.length" role="status">Carregando...</p>
      <!-- A tela que vai ser desviada não chega a montar, para não consultar a API à toa. -->
      <template v-else-if="rota.meta.grupo === 'Decidir' && (!situacao || desvio(rota, situacao))">
        <h1>{{ rota.meta.titulo }}</h1>
        <AvisoErro v-if="erro" :mensagem="erro.message" :ocupado="carregando" @tentar="atualizar" />
        <p v-else role="status">Carregando...</p>
      </template>
      <!-- A chave remonta a tela quando o endereço muda (de um SKU para outro). -->
      <RouterView v-else v-slot="{ Component }">
        <component :is="Component" :key="rota.path" />
      </RouterView>
    </main>
  </div>
</template>

<style scoped>
.moldura {
  display: grid;
  grid-template-columns: 15rem minmax(0, 1fr);
  min-height: 100vh;
}

.conteudo {
  width: 100%;
  max-width: 56rem;
  padding: 2rem;
}

@media (max-width: 48rem) {
  .moldura {
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: auto 1fr;
  }

  .conteudo {
    padding: 1rem;
  }
}
</style>
