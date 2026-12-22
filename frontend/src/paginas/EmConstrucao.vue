<script setup lang="ts">
import { useRoute } from 'vue-router'

const rota = useRoute()
</script>

<template>
  <h1>{{ rota.meta.titulo }}</h1>
  <p>Esta tela ainda será criada.</p>
</template>
