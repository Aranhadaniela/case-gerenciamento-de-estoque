<script setup lang="ts">
import { nextTick, useTemplateRef } from 'vue'
import { buscarVisaoGeral } from '@/api/visaoGeral'
import CapitalEmEstoque from '@/componentes/CapitalEmEstoque.vue'
import EstadoConsulta from '@/componentes/EstadoConsulta.vue'
import OQueFazer from '@/componentes/OQueFazer.vue'
import { useConsulta } from '@/composables/useConsulta'

const { dados, erro, carregando, carregar } = useConsulta(buscarVisaoGeral)

const pagina = useTemplateRef('pagina')

// O botão fica desligado durante a tentativa e perde o foco: ele volta para um lugar útil.
async function tentarDeNovo() {
  await carregar()
  await nextTick()
  pagina.value?.querySelector<HTMLElement>(dados.value ? 'h1' : '.aviso button, .aviso a')?.focus()
}
</script>

<template>
  <div ref="pagina">
    <h1 tabindex="-1">Visão geral</h1>
    <EstadoConsulta v-if="!dados" :erro="erro" :carregando="carregando" @tentar="tentarDeNovo" />
    <template v-else>
      <CapitalEmEstoque
        :capital="dados.capital_em_estoque"
        :parado="dados.estoque_parado.capital_parado"
      />
      <OQueFazer :visao="dados" />
    </template>
  </div>
</template>
