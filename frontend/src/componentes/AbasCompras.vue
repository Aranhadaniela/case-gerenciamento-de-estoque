<!-- Os três grupos de compras, em abas. -->
<script setup lang="ts">
import { computed } from 'vue'
import { formatarReais } from '@/composables/formatos'
import { doGrupo, GRUPOS, porProduto } from '@/composables/textosDeCompras'
import { POR_VEZ, useAbaNoEndereco } from '@/composables/useAbaNoEndereco'
import type { ComprasSugeridas } from '@/tipos/api'
import Abas from './Abas.vue'
import ListaPorProduto from './ListaPorProduto.vue'
import ListaSugestoes from './ListaSugestoes.vue'

const props = defineProps<{ compras: ComprasSugeridas }>()

const { ativa, limites } = useAbaNoEndereco(POR_VEZ)
// Uma resposta só: separar e ordenar não chama a API.
const listas = computed(() => ({
  agora: doGrupo(props.compras.sugestoes, 'agora'),
  proximas: doGrupo(props.compras.sugestoes, 'proximas'),
  fora_do_orcamento: doGrupo(props.compras.sugestoes, 'fora_do_orcamento'),
}))

const abas = computed(() =>
  GRUPOS.map((g) => ({ ...g, quantidade: props.compras.totais.grupos[g.id].sugestoes })),
)
</script>

<template>
  <Abas v-slot="{ aba: g }" :abas="abas" :ativa="ativa" rotulo="Grupos de compras" @escolher="ativa = $event">
    <p>
      {{ g.quantidade === 1 ? g.explicacaoDeUma : g.explicacao }}
      Valor total: {{ formatarReais(compras.totais.grupos[g.id].valor) }}.
    </p>
    <p v-if="!listas[g.id].length" class="cartao">{{ g.vazio }}</p>
    <ListaPorProduto
      v-else-if="g.id === 'fora_do_orcamento'"
      v-model:limite="limites[g.id]"
      :produtos="porProduto(listas[g.id])"
    />
    <ListaSugestoes
      v-else
      v-model:limite="limites[g.id]"
      :sugestoes="listas[g.id]"
      :rotulo="g.nome"
    />
  </Abas>
</template>
