<!-- A decisão de um item, dentro da lista. O estado fica em useDecisao. -->
<script setup lang="ts">
import { onMounted, useId, useTemplateRef } from 'vue'
import { RouterLink } from 'vue-router'
import type { ErroApi } from '@/api/cliente'
import { formatarDecimal, formatarNumero, formatarReais } from '@/composables/formatos'
import { DECISOES, O_QUE_E, textoDaUltimaVenda } from '@/composables/textosDoEstoqueParado'
import { MAX_OBSERVACAO, tamanho, textoDaFalha } from '@/composables/useDecisao'
import type { ItemParado, StatusDecisao } from '@/tipos/api'

defineProps<{
  item: ItemParado
  enviando: boolean
  longa: boolean
  faltaOpcao: boolean
  erro: ErroApi | null
}>()
const emit = defineEmits<{ salvar: []; cancelar: []; atualizar: [] }>()
const status = defineModel<StatusDecisao | ''>('status', { required: true })
const observacao = defineModel<string>('observacao', { required: true })

const id = useId()
const raiz = useTemplateRef('raiz')
// Como num grupo de opções: o foco vai para a marcada, ou para a primeira.
onMounted(() => {
  const opcao = raiz.value?.querySelector<HTMLElement>('input:checked')
  ;(opcao ?? raiz.value?.querySelector<HTMLElement>('input'))?.focus()
})
</script>

<template>
  <form :id="`decisao-${item.sku}`" ref="raiz" class="decisao" novalidate @submit.prevent="emit('salvar')">
    <dl class="dados">
      <div><dt>Estoque atual</dt><dd>{{ formatarDecimal(item.estoque_atual) }} un</dd></div>
      <div><dt>Excedente em unidades</dt><dd>{{ formatarDecimal(item.excedente_unidades) }} un</dd></div>
      <div><dt>Excedente em reais</dt><dd>{{ formatarReais(item.excedente_valor) }}</dd></div>
      <div><dt>Última venda</dt><dd>{{ textoDaUltimaVenda(item) }}</dd></div>
      <div><dt>Custo unitário</dt><dd>{{ formatarReais(item.custo_unitario) }}</dd></div>
      <div><dt>Preço de venda</dt><dd>{{ formatarReais(item.preco_venda) }}</dd></div>
      <div><dt>Preço mínimo com o desconto máximo</dt><dd>{{ formatarReais(item.preco_minimo) }}</dd></div>
    </dl>
    <p v-if="item.abaixo_do_custo" class="aviso">
      Com o desconto máximo, o preço fica abaixo do custo.
    </p>

    <fieldset
      :disabled="enviando"
      :aria-describedby="faltaOpcao ? `${id}-falta` : undefined"
    >
      <legend>Decisão</legend>
      <div class="opcoes">
        <div v-for="d in DECISOES" :key="d.id">
          <label>
            <input
              v-model="status"
              type="radio"
              :name="`${id}-decisao`"
              :value="d.id"
              :aria-describedby="`${id}-${d.id}`"
            />
            {{ d.nome }}
          </label>
          <p :id="`${id}-${d.id}`" class="ajuda">{{ O_QUE_E[d.id] }}</p>
        </div>
      </div>
      <p v-if="faltaOpcao && status === ''" :id="`${id}-falta`" class="erro" role="alert">
        <strong>Erro:</strong> Escolha uma opção.
      </p>

      <label :for="`${id}-obs`" class="rotulo">Observação (opcional)</label>
      <textarea
        :id="`${id}-obs`"
        v-model="observacao"
        rows="3"
        :aria-invalid="longa ? 'true' : undefined"
        :aria-describedby="`${id}-ajuda ${id}-conta`"
      />
      <p :id="`${id}-ajuda`" class="ajuda">
        Escreva o que foi decidido. Ex.: liquidar com desconto, devolver ao fornecedor ou parar de
        comprar.
      </p>
      <p :id="`${id}-conta`" :class="longa ? 'erro' : 'ajuda'">
        <strong v-if="longa">Erro: </strong>{{ formatarNumero(tamanho(observacao)) }} de
        {{ formatarNumero(MAX_OBSERVACAO) }} caracteres.
      </p>
    </fieldset>

    <div v-if="erro" class="aviso falha" role="alert" tabindex="-1">
      <p><strong>Erro:</strong> {{ textoDaFalha(erro) }}</p>
      <!-- Sem resposta, não dá para saber se o servidor chegou a gravar. -->
      <p v-if="erro.codigo === 'api_desligada'">
        Não deu para confirmar que a decisão foi salva. O que você digitou continua aqui.
      </p>
      <p v-else>Nada foi salvo. O que você digitou continua aqui.</p>
      <RouterLink v-if="erro.codigo === 'dados_nao_carregados'" to="/arquivos">
        Enviar arquivos
      </RouterLink>
      <button
        v-if="erro.codigo === 'sku_nao_encontrado'"
        type="button"
        class="secundario"
        @click="emit('atualizar')"
      >
        Atualizar a lista
      </button>
    </div>

    <div class="botoes">
      <button type="submit" :disabled="enviando">
        {{ enviando ? 'Salvando...' : 'Salvar decisão' }}
      </button>
      <button type="button" class="secundario" :disabled="enviando" @click="emit('cancelar')">
        Cancelar
      </button>
    </div>
  </form>
</template>

<style scoped>
.decisao {
  margin-top: 0.75rem;
  padding-top: 0.75rem;
  border-top: 1px solid var(--cor-borda);
}

fieldset {
  min-width: 0;
  margin: 0;
  padding: 0;
  border: 0;
}

legend {
  padding: 0;
  font-weight: 600;
}

.opcoes {
  display: grid;
  gap: 0.5rem;
  margin-bottom: 0.75rem;
}

.rotulo {
  display: block;
  font-weight: 500;
}

textarea {
  width: 100%;
  padding: 0.45rem 0.6rem;
  border: 1px solid #767676;
  border-radius: 8px;
  font: inherit;
  resize: vertical;
}

textarea[aria-invalid='true'] {
  border: 2px solid var(--cor-principal);
}

.ajuda,
.erro {
  margin: 0.25rem 0 0;
  font-size: 0.8125rem;
}

.erro {
  color: #9a0d55;
}
</style>
