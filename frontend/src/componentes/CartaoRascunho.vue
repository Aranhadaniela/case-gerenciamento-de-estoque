<!-- Um pedido para um fornecedor. Os números vêm da API; nada é somado aqui. -->
<script setup lang="ts">
import { nextTick, ref, useId, useTemplateRef } from 'vue'
import { RouterLink } from 'vue-router'
import DialogoSair from './DialogoSair.vue'
import MensagemDoRascunho from './MensagemDoRascunho.vue'
import {
  formatarData,
  formatarDataHora,
  formatarNumero,
  formatarReais,
  SEM_CALCULO,
} from '@/composables/formatos'
import { textoDaAntecipacao, textoDaSituacaoDoRascunho } from '@/composables/textosDoAgente'
import { textoDaQuantidade } from '@/composables/textosDeCompras'
import type { Rascunho } from '@/tipos/api'

const props = defineProps<{ rascunho: Rascunho; ocupado: boolean; falha: string }>()
const emit = defineEmits<{ decidir: [status: 'aprovado' | 'descartado']; atualizar: [] }>()

const id = useId()
const perguntando = ref(false)
const titulo = useTemplateRef('titulo')
const botaoDescartar = useTemplateRef('botaoDescartar')

async function descartar(sim: boolean) {
  perguntando.value = false
  if (!sim) {
    // O botão é recriado quando a pergunta sai: o foco volta para o novo.
    await nextTick()
    botaoDescartar.value?.focus()
    return
  }
  emit('decidir', 'descartado')
  // O botão que abriu a pergunta vai sumir: o foco fica no título do pedido.
  await nextTick()
  titulo.value?.focus()
}
</script>

<template>
  <article class="cartao" :aria-labelledby="`${id}-titulo`">
    <h3 :id="`${id}-titulo`" ref="titulo" tabindex="-1">
      {{ rascunho.nome_fornecedor }} ({{ rascunho.fornecedor }})
    </h3>
    <p class="situacao">
      {{ textoDaSituacaoDoRascunho(rascunho.status)
      }}<template v-if="rascunho.status === 'aprovado' && rascunho.decidido_em">
        em {{ formatarDataHora(rascunho.decidido_em) }}</template
      >
    </p>
    <dl class="dados">
      <div>
        <dt>Valor total</dt>
        <dd>{{ formatarReais(rascunho.valor_total) }}</dd>
      </div>
      <div>
        <dt>Unidades</dt>
        <dd>{{ rascunho.unidades_total === null ? SEM_CALCULO : formatarNumero(rascunho.unidades_total) }}</dd>
      </div>
    </dl>
    <p v-if="rascunho.pedido_ao_fornecedor === 'antecipar_entrega'" class="alerta">
      Este pedido pede ao fornecedor para antecipar a entrega.
    </p>

    <!-- Interpolação do Vue: o texto da IA é sempre texto, nunca HTML. -->
    <h4>Justificativa <span class="ia">Texto da IA</span></h4>
    <p class="livre">{{ rascunho.justificativa }}</p>
    <!-- Riscos em texto solto são de preparações antigas, escritos pela IA. -->
    <h4>
      Riscos
      <span v-if="rascunho.riscos.length" class="ia">{{
        rascunho.riscos.some((r) => typeof r === 'string') ? 'Texto da IA' : 'Calculado pelo app'
      }}</span>
    </h4>
    <ul v-if="rascunho.riscos.length">
      <li v-for="(risco, i) in rascunho.riscos" :key="i" class="livre">
        {{ typeof risco === 'string' ? risco : `${risco.sku}. ${risco.texto}` }}
      </li>
    </ul>
    <p v-else>Nenhum risco apontado.</p>

    <div class="lista-tabela">
      <table role="table" :aria-label="`Compras do pedido para ${rascunho.nome_fornecedor}`">
        <thead role="rowgroup">
          <tr role="row">
            <th role="columnheader" scope="col">Produto</th>
            <th role="columnheader" scope="col" class="numero">Quantidade</th>
            <th role="columnheader" scope="col" class="numero">Valor</th>
            <th role="columnheader" scope="col">Pedir em</th>
            <th role="columnheader" scope="col">Chegada prevista</th>
          </tr>
        </thead>
        <tbody role="rowgroup">
          <tr v-for="item in rascunho.itens" :key="item.id" role="row">
            <td role="cell" class="produto">
              <RouterLink
                class="descricao"
                :to="{ name: 'ficha', params: { sku: item.sku }, query: { de: 'preparar-pedidos' } }"
              >
                {{ item.descricao }}
              </RouterLink>
              <span>{{ item.sku }}</span>
              <span v-if="item.dias_antecipados" class="alerta">
                {{ textoDaAntecipacao(item.dias_antecipados, formatarReais(item.custo_antecipacao)) }}
              </span>
              <span v-if="item.chega_depois_da_falta" class="alerta">
                Chega depois que o estoque acaba<template v-if="item.data_estoque_acaba"
                  >, em {{ formatarData(item.data_estoque_acaba) }}</template
                >.
              </span>
            </td>
            <td role="cell" data-rotulo="Quantidade" class="numero">
              {{ textoDaQuantidade(item.quantidade_unidades, item.caixas) }}
            </td>
            <td role="cell" data-rotulo="Valor" class="numero">{{ formatarReais(item.valor) }}</td>
            <td role="cell" data-rotulo="Pedir em">{{ formatarData(item.data_pedido) }}</td>
            <td role="cell" data-rotulo="Chegada prevista">
              {{ formatarData(item.chegada_prevista) }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="falha" class="aviso" role="alert">
      <p>{{ falha }}</p>
      <button type="button" class="secundario" @click="emit('atualizar')">Atualizar a tela</button>
    </div>

    <DialogoSair
      v-if="perguntando"
      titulo="Descartar este pedido?"
      :texto="`Pedido para ${rascunho.nome_fornecedor}. Não dá para voltar atrás.`"
      continuar="Manter o pedido"
      sair="Descartar pedido"
      @decidir="descartar"
    />
    <div v-else-if="rascunho.status === 'pendente'" class="botoes">
      <button
        type="button"
        :disabled="ocupado"
        :aria-label="`Aprovar: ${rascunho.nome_fornecedor}`"
        @click="emit('decidir', 'aprovado')"
      >
        Aprovar
      </button>
      <button
        ref="botaoDescartar"
        type="button"
        class="secundario"
        :disabled="ocupado"
        :aria-label="`Descartar: ${rascunho.nome_fornecedor}`"
        @click="perguntando = true"
      >
        Descartar
      </button>
    </div>
    <MensagemDoRascunho
      v-if="rascunho.status === 'aprovado'"
      :rascunho="rascunho.id"
      :fornecedor="rascunho.nome_fornecedor"
    >
      <button
        v-if="!perguntando"
        ref="botaoDescartar"
        type="button"
        class="secundario"
        :disabled="ocupado"
        :aria-label="`Descartar: ${rascunho.nome_fornecedor}`"
        @click="perguntando = true"
      >
        Descartar
      </button>
    </MensagemDoRascunho>
  </article>
</template>

<style scoped>
h3 {
  margin: 0;
  font-size: 1.0625rem;
  overflow-wrap: anywhere;
}

h4 {
  margin: 1rem 0 0.25rem;
  font-size: 0.9375rem;
}

h4 + p,
h4 + ul {
  margin-top: 0;
}

.situacao {
  margin: 0.25rem 0;
  font-weight: 600;
}

.alerta {
  color: var(--cor-aviso-texto);
}

.livre {
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}
</style>
