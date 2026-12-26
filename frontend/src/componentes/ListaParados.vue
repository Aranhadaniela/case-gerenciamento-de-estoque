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
          <div class="titulo">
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
          <!-- Pendente é o normal e não se diz. Um código desconhecido aparece como veio. -->
          <span v-if="!['pendente', 'decidido'].includes(item.decisao)" class="etiqueta">
            {{ textoDaSituacao(item.decisao) }}
          </span>
          </div>
          <p class="codigo">{{ item.sku }} · Fornecedor {{ item.fornecedor }}</p>
        </div>
      </div>

      <p v-if="item.item_novo" class="novo">
        Produto novo: pode ainda não ter tido tempo de vender.
      </p>
      <dl class="dados">
        <div><dt>Motivo</dt><dd>{{ textoDoMotivoParado(item.motivo, item.cobertura_dias) }}</dd></div>
        <div><dt>Capital parado</dt><dd>{{ formatarReais(item.capital) }}</dd></div>
        <div><dt>Custo por ano</dt><dd>{{ formatarReais(item.custo_anual_manter) }}</dd></div>
        <div><dt>Ação sugerida</dt><dd>{{ textoDaAcao(item.acao_sugerida) }}</dd></div>
      </dl>
      <!-- Interpolação do Vue: sempre texto, nunca HTML. -->
      <p v-if="item.observacao_decisao && aberto !== item.sku" class="observacao"
      >Observação: {{ item.observacao_decisao }}</p>
      <p v-if="salvo === item.sku" class="salvo" aria-hidden="true">Decisão salva.</p>
      <slot v-if="aberto === item.sku" :item="item" />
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
  position: relative;
  container-type: inline-size;
  overflow-wrap: anywhere;
}

.titulo {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.25rem 0.75rem;
}

.etiqueta {
  padding: 0 0.5rem;
  border-radius: 999px;
  background: var(--cor-aviso-fundo);
  color: var(--cor-aviso-texto);
  font-size: 0.8125rem;
  font-weight: 600;
}

.decidir {
  margin-top: 0.5rem;
}

/* Tela larga: os quatro dados numa linha, e o botão no canto de cima. */
@container (min-width: 40rem) {
  .dados {
    grid-template-columns: 1.6fr 1fr 1fr 1.4fr;
  }

  .topo {
    padding-right: 8rem;
  }

  .decidir {
    position: absolute;
    top: 1rem;
    right: 1.25rem;
    margin: 0;
  }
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
