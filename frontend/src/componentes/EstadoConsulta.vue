<!-- O que aparece enquanto uma tela não tem a resposta. Usado junto de useConsulta. -->
<script setup lang="ts">
import { RouterLink } from 'vue-router'
import type { ErroApi } from '@/api/cliente'
import AvisoErro from './AvisoErro.vue'

defineProps<{ erro: ErroApi | null; carregando: boolean }>()
defineEmits<{ tentar: [] }>()
</script>

<template>
  <div v-if="erro?.codigo === 'parametros_fora_dos_limites'" class="aviso" role="alert">
    <p>
      Um parâmetro salvo está fora dos limites atuais e precisa ser corrigido para o cálculo ser
      feito.
    </p>
    <RouterLink class="botao" to="/parametros">Corrigir parâmetros</RouterLink>
  </div>
  <AvisoErro
    v-else-if="erro"
    :mensagem="erro.message"
    :ocupado="carregando"
    @tentar="$emit('tentar')"
  />
  <p v-else role="status">Calculando...</p>
</template>
