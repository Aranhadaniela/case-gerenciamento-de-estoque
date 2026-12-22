<script setup lang="ts">
defineProps<{ mensagem: string; ocupado?: boolean }>()
defineEmits<{ tentar: [] }>()
</script>

<template>
  <div class="aviso" role="alert">
    <p><strong>Erro:</strong> {{ mensagem }}</p>
    <button type="button" :disabled="ocupado" @click="$emit('tentar')">Tentar de novo</button>
  </div>
</template>
