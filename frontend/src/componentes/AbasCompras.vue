<!-- Três abas. Setas, Home e End trocam de aba; Tab entra no conteúdo. -->
<script setup lang="ts">
import { computed, useTemplateRef } from 'vue'
import { formatarReais } from '@/composables/formatos'
import { doGrupo, GRUPOS, porProduto } from '@/composables/textosDeCompras'
import { useAbaNoEndereco } from '@/composables/useAbaNoEndereco'
import type { ComprasSugeridas } from '@/tipos/api'
import ListaPorProduto from './ListaPorProduto.vue'
import ListaSugestoes from './ListaSugestoes.vue'

const props = defineProps<{ compras: ComprasSugeridas }>()

const { ativa, limites } = useAbaNoEndereco()
// Uma resposta só: separar e ordenar não chama a API.
const listas = computed(() => ({
  agora: doGrupo(props.compras.sugestoes, 'agora'),
  proximas: doGrupo(props.compras.sugestoes, 'proximas'),
  fora_do_orcamento: doGrupo(props.compras.sugestoes, 'fora_do_orcamento'),
}))

const barra = useTemplateRef('barra')

function aoTeclar(evento: KeyboardEvent) {
  const atual = GRUPOS.findIndex((g) => g.id === ativa.value)
  const destino: Record<string, number> = {
    ArrowRight: (atual + 1) % GRUPOS.length,
    ArrowLeft: (atual - 1 + GRUPOS.length) % GRUPOS.length,
    Home: 0,
    End: GRUPOS.length - 1,
  }
  const novo = destino[evento.key]
  if (novo === undefined) return
  evento.preventDefault()
  ativa.value = GRUPOS[novo]!.id
  barra.value?.querySelectorAll<HTMLElement>('[role="tab"]')[novo]?.focus()
}
</script>

<template>
  <div ref="barra" class="abas" role="tablist" aria-label="Grupos de compras" @keydown="aoTeclar">
    <button
      v-for="g in GRUPOS"
      :id="`aba-${g.id}`"
      :key="g.id"
      type="button"
      role="tab"
      :aria-selected="ativa === g.id"
      :aria-controls="`painel-${g.id}`"
      :tabindex="ativa === g.id ? 0 : -1"
      @click="ativa = g.id"
    >
      {{ g.nome }} ({{ compras.totais.grupos[g.id].sugestoes }})
    </button>
  </div>

  <div
    v-for="g in GRUPOS"
    v-show="ativa === g.id"
    :id="`painel-${g.id}`"
    :key="g.id"
    role="tabpanel"
    :aria-labelledby="`aba-${g.id}`"
    tabindex="0"
  >
    <template v-if="ativa === g.id">
      <p>
        {{ compras.totais.grupos[g.id].sugestoes === 1 ? g.explicacaoDeUma : g.explicacao }}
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
    </template>
  </div>
</template>

<style scoped>
.abas {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem;
  border-bottom: 2px solid var(--cor-borda);
}

[role='tab'] {
  padding: 0.5rem 0.75rem;
  border: 0;
  border-bottom: 3px solid transparent;
  border-radius: 0;
  background: transparent;
  color: var(--cor-texto);
  font-weight: 500;
}

[role='tab'][aria-selected='true'] {
  border-bottom-color: var(--cor-principal);
  font-weight: 700;
}
</style>
