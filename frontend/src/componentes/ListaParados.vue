<!-- Os itens de uma aba, 50 por vez. O formulário do item aberto entra pelo slot. -->
<script setup lang="ts">
import { computed, nextTick, useTemplateRef } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { formatarReais } from '@/composables/formatos'
import {
  textoDaAcao,
  textoDaSituacao,
  textoDoMotivoParado,
} from '@/composables/textosDoEstoqueParado'
import type { ItemParado } from '@/tipos/api'

const POR_VEZ = 50

const props = defineProps<{
  itens: ItemParado[]
  aberto: string | null // SKU com o formulário à mostra
  salvo: string | null // SKU salvo agora há pouco, que continuou nesta aba
  ocupado: boolean
}>()
const limite = defineModel<number>('limite', { required: true })
const emit = defineEmits<{ decidir: [item: ItemParado] }>()
defineSlots<{ default(p: { item: ItemParado }): unknown }>()

const rota = useRoute()
const visiveis = computed(() => props.itens.slice(0, limite.value))
const lista = useTemplateRef('lista')

async function mostrarMais() {
  const primeiroNovo = limite.value
  limite.value += POR_VEZ
  await nextTick()
  lista.value?.querySelectorAll<HTMLElement>('h2')[primeiroNovo]?.focus()
}
</script>

<template>
  <ul ref="lista" aria-label="Produtos parados">
    <li v-for="item in visiveis" :key="item.sku" class="cartao" :data-sku="item.sku">
      <div class="topo">
        <div class="nome">
          <h2 tabindex="-1">
            <RouterLink
              :to="{
                name: 'ficha',
                params: { sku: item.sku },
                query: { ...rota.query, de: 'estoque-parado' },
              }"
            >
              {{ item.descricao }}
            </RouterLink>
          </h2>
          <p class="codigo">{{ item.sku }} · Fornecedor {{ item.fornecedor }}</p>
        </div>
        <button
          v-if="aberto !== item.sku"
          type="button"
          class="secundario decidir"
          :disabled="ocupado"
          :aria-label="`${item.decisao === 'decidido' ? 'Alterar' : 'Decidir'}: ${item.descricao}`"
          @click="emit('decidir', item)"
        >
          {{ item.decisao === 'decidido' ? 'Alterar' : 'Decidir' }}
        </button>
      </div>

      <p v-if="item.item_novo" class="novo">
        Produto novo: pode ainda não ter tido tempo de vender.
      </p>
      <dl class="dados">
        <div><dt>Motivo</dt><dd>{{ textoDoMotivoParado(item.motivo, item.cobertura_dias) }}</dd></div>
        <div><dt>Capital parado</dt><dd>{{ formatarReais(item.capital) }}</dd></div>
        <div><dt>Custo por ano</dt><dd>{{ formatarReais(item.custo_anual_manter) }}</dd></div>
        <div><dt>Ação sugerida</dt><dd>{{ textoDaAcao(item.acao_sugerida) }}</dd></div>
        <div><dt>Decisão</dt><dd>{{ textoDaSituacao(item.decisao) }}</dd></div>
      </dl>
      <!-- Interpolação do Vue: sempre texto, nunca HTML. -->
      <p v-if="item.observacao_decisao && aberto !== item.sku" class="observacao">
        Observação: {{ item.observacao_decisao }}
      </p>
      <p v-if="salvo === item.sku" class="salvo" aria-hidden="true">Decisão salva.</p>
      <slot v-if="aberto === item.sku" :item="item" />
    </li>
  </ul>
  <button v-if="itens.length > limite" type="button" class="secundario" @click="mostrarMais">
    Mostrar mais
  </button>
</template>

<style scoped>
ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  overflow-wrap: anywhere;
}

.topo {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.5rem 1rem;
}

.nome {
  flex: 1 1 14rem;
  min-width: 0;
}

h2 {
  margin: 0;
  font-size: 1rem;
}

.codigo {
  margin: 0;
  font-size: 0.875rem;
}

.novo {
  margin: 0.5rem 0 0;
  font-size: 0.875rem;
  color: var(--cor-aviso-texto);
}

.observacao {
  margin: 0;
  font-size: 0.875rem;
  white-space: pre-wrap;
}

.salvo {
  margin: 0.5rem 0 0;
  font-weight: 600;
}
</style>
