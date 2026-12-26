<script setup lang="ts">
import { useTemplateRef } from 'vue'
import { buscarVisaoGeral } from '@/api/visaoGeral'
import CapitalEmEstoque from '@/componentes/CapitalEmEstoque.vue'
import EstadoConsulta from '@/componentes/EstadoConsulta.vue'
import OQueFazer from '@/componentes/OQueFazer.vue'
import { useConsulta } from '@/composables/useConsulta'

const pagina = useTemplateRef('pagina')
const { dados, erro, carregando, tentarDeNovo } = useConsulta(buscarVisaoGeral, pagina)
</script>

<template>
  <div ref="pagina">
    <h1 tabindex="-1">Visão geral</h1>
    <p>O que precisa da sua atenção? Veja as três decisões e abra a que quiser tratar.</p>
    <EstadoConsulta v-if="!dados" :erro="erro" :carregando="carregando" @tentar="tentarDeNovo" />
    <template v-else>
      <CapitalEmEstoque
        :capital="dados.capital_em_estoque"
        :parado="dados.estoque_parado.capital_parado"
        :excedente="dados.estoque_parado.excedente_valor"
      />
      <OQueFazer :visao="dados" />
    </template>
  </div>
</template>
