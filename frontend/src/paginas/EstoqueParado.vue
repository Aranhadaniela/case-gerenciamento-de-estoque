<script setup lang="ts">
import { computed, nextTick, ref, useTemplateRef, watch } from 'vue'
import { onBeforeRouteUpdate, RouterLink } from 'vue-router'
import { buscarEstoqueParado } from '@/api/estoqueParado'
import Abas from '@/componentes/Abas.vue'
import AjudaTermo from '@/componentes/AjudaTermo.vue'
import DialogoSair from '@/componentes/DialogoSair.vue'
import EstadoConsulta from '@/componentes/EstadoConsulta.vue'
import FormDecisao from '@/componentes/FormDecisao.vue'
import ListaParados from '@/componentes/ListaParados.vue'
import { formatarDecimal, formatarNumero, formatarReais } from '@/composables/formatos'
import {
  abaDaDecisao,
  NOME_DA_ABA,
  ordenar,
  textoDoExcedente,
  textoNaoAvaliado,
  type Aba,
} from '@/composables/textosDoEstoqueParado'
import { useAbaNoEndereco } from '@/composables/useAbaNoEndereco'
import { useConsulta } from '@/composables/useConsulta'
import { useDecisao } from '@/composables/useDecisao'
import { useSaidaSemSalvar } from '@/composables/useSaidaSemSalvar'
import type { ItemParado } from '@/tipos/api'

const pagina = useTemplateRef('pagina')
const { dados, erro, carregando, carregar, tentarDeNovo } = useConsulta(buscarEstoqueParado, pagina)
const { ativa, limites } = useAbaNoEndereco<Aba>({ para_decidir: 50, decididos: 50 })
const decisao = useDecisao()
const { aberto, rascunho, enviando, mudou, longa, faltaOpcao } = decisao
const { perguntando, decidir, confirmar } = useSaidaSemSalvar(mudou)

const mensagem = ref('')
const salvoAqui = ref<string | null>(null)

// Uma consulta só, sem filtro: a separação e a ordem são feitas aqui.
const listas = computed(() => {
  const itens = ordenar(dados.value?.itens ?? [])
  return {
    para_decidir: itens.filter((i) => abaDaDecisao(i.decisao) === 'para_decidir'),
    decididos: itens.filter((i) => abaDaDecisao(i.decisao) === 'decididos'),
  }
})
const abas = computed(() =>
  (Object.keys(NOME_DA_ABA) as Aba[]).map((id) => ({
    id,
    nome: NOME_DA_ABA[id],
    quantidade: dados.value?.totais.decisoes[id] ?? 0,
  })),
)
const VAZIAS: Record<Aba, string> = {
  para_decidir: 'Nada para decidir.',
  decididos: 'Nenhum produto decidido ainda.',
}

function limparAviso() {
  mensagem.value = ''
  salvoAqui.value = null
}

// Um item que saiu da lista não pode ficar com um rascunho escondido.
watch(dados, (novos) => {
  decisao.esquecerGravadas()
  if (aberto.value && !novos?.itens.some((i) => i.sku === aberto.value?.sku)) decisao.fechar()
})

const doItem = (sku: string, seletor: string) =>
  [...(pagina.value?.querySelectorAll<HTMLElement>('li[data-sku]') ?? [])]
    .find((li) => li.dataset.sku === sku)
    ?.querySelector<HTMLElement>(seletor)

async function abrir(item: ItemParado) {
  if (enviando.value || !(await confirmar())) return
  limparAviso()
  decisao.abrir(item)
}

async function trocarDeAba(aba: Aba) {
  if (aba === ativa.value || enviando.value || !(await confirmar())) return
  limparAviso()
  decisao.fechar()
  ativa.value = aba
  await nextTick()
  pagina.value?.querySelector<HTMLElement>(`#aba-${aba}`)?.focus()
}

// O endereço também troca de aba: pelo menu ou pelo "voltar" do navegador.
onBeforeRouteUpdate(async (para) => {
  if ((para.query.aba === 'decididos' ? 'decididos' : 'para_decidir') === ativa.value) return true
  if (!(await confirmar())) return false
  limparAviso()
  decisao.fechar()
  return true
})

async function cancelar() {
  const sku = aberto.value?.sku
  decisao.fechar()
  await nextTick()
  if (sku) doItem(sku, '.decidir')?.focus()
}

async function salvar() {
  limparAviso()
  const item = aberto.value
  const salva = await decisao.salvar()
  await nextTick()
  if (!salva || !item) {
    // Nesta ordem: o erro da API, o campo longo demais e, por fim, a opção que falta.
    const alvos = ['.falha', 'textarea[aria-invalid="true"]', 'input[type="radio"]']
    alvos.map((a) => pagina.value?.querySelector<HTMLElement>(a)).find(Boolean)?.focus()
    return
  }
  // A pessoa pode ter saído da tela durante o envio.
  if (!pagina.value) return
  const destino = abaDaDecisao(salva.status)
  const mudouDeAba = destino !== abaDaDecisao(item.decisao)
  decisao.fechar()
  mensagem.value = mudouDeAba
    ? `Decisão salva. "${item.descricao}" foi para "${NOME_DA_ABA[destino]}".`
    : 'Decisão salva.'
  if (!mudouDeAba) salvoAqui.value = item.sku
  await nextTick()
  if (mudouDeAba) pagina.value.querySelector<HTMLElement>('.confirmacao')?.focus()
  else doItem(item.sku, '.decidir')?.focus()
  await carregar() // as abas e os totais; a lista continua na tela enquanto isso
}

async function atualizarLista() {
  await carregar()
  await nextTick()
  pagina.value?.querySelector<HTMLElement>(erro.value ? '.desatualizada button' : 'h1')?.focus()
}
</script>

<template>
  <div ref="pagina">
    <h1 tabindex="-1">Estoque parado</h1>
    <p>O que fazer com o que não está vendendo? Abra um produto e registre sua decisão.</p>
    <p>O app só registra a sua escolha. Não muda preço, estoque nem compras.</p>
    <DialogoSair
      v-if="perguntando"
      titulo="Descartar o que não foi salvo?"
      texto="A decisão que você começou a preencher será perdida."
      continuar="Continuar preenchendo"
      sair="Descartar"
      @decidir="decidir"
    />
    <EstadoConsulta v-if="!dados" :erro="erro" :carregando="carregando" @tentar="tentarDeNovo" />
    <template v-else>
      <p v-if="dados.totais.skus_parados === 0" class="resumo">Nada parado no momento.</p>
      <AjudaTermo v-else termo="capital">
        <div>
          <p class="resumo">
            Capital parado: {{ formatarReais(dados.totais.capital_dos_skus_parados) }}.
          </p>
          <p v-if="dados.totais.excedente_total !== null">
            {{ textoDoExcedente(dados.totais.excedente_total) }}
          </p>
          <p class="resumo">
            Ainda sem decisão: {{ formatarReais(dados.capital_sem_decisao) }}. Manter custa
            {{ formatarReais(dados.totais.custo_anual_manter) }} por ano.
          </p>
        </div>
      </AjudaTermo>

      <div role="status">
        <p v-if="mensagem" class="cartao confirmacao" tabindex="-1">{{ mensagem }}</p>
      </div>
      <div v-if="erro" class="aviso desatualizada" role="alert">
        <p>
          <strong>Erro:</strong>
          {{ mensagem ? 'A decisão foi salva, mas a lista não foi atualizada.' : 'A lista não foi atualizada.' }}
          {{ erro.message }}
        </p>
        <RouterLink
          v-if="erro.codigo === 'parametros_fora_dos_limites'"
          class="botao"
          to="/parametros"
        >
          Corrigir parâmetros
        </RouterLink>
        <button v-else type="button" :disabled="carregando" @click="atualizarLista">
          Atualizar a lista
        </button>
      </div>

      <Abas
        v-slot="{ aba }"
        :abas="abas"
        :ativa="ativa"
        rotulo="Situação das decisões"
        @escolher="trocarDeAba"
      >
        <p v-if="!listas[aba.id].length" class="cartao">{{ VAZIAS[aba.id] }}</p>
        <ListaParados
          v-else
          v-model:limite="limites[aba.id]"
          :itens="listas[aba.id]"
          :aberto="aberto?.sku ?? null"
          :salvo="salvoAqui"
          :ocupado="enviando"
          @decidir="abrir"
        >
          <template #default="{ item }">
            <FormDecisao
              v-model:status="rascunho.status"
              v-model:observacao="rascunho.observacao"
              :item="item"
              :enviando="enviando"
              :longa="longa"
              :falta-opcao="faltaOpcao"
              :erro="decisao.erro.value"
              @salvar="salvar"
              @cancelar="cancelar"
              @atualizar="atualizarLista"
            />
          </template>
        </ListaParados>
      </Abas>

      <details v-if="dados.nao_avaliados.length" class="cartao">
        <summary>
          {{
            dados.nao_avaliados.length === 1
              ? '1 produto sem dados para avaliar'
              : `${formatarNumero(dados.nao_avaliados.length)} produtos sem dados para avaliar`
          }}
        </summary>
        <p>Não contam como parados.</p>
        <ul>
          <li v-for="p in dados.nao_avaliados" :key="p.sku">
            <strong>{{ p.descricao }}</strong> ({{ p.sku }}): estoque de
            {{ formatarDecimal(p.estoque_atual) }} un, capital de {{ formatarReais(p.capital) }}.
            {{ textoNaoAvaliado(p.motivo) }}.
          </li>
        </ul>
      </details>
    </template>
  </div>
</template>

<style scoped>
.resumo {
  font-size: 1.125rem;
  font-weight: 600;
}

.confirmacao {
  font-weight: 600;
  overflow-wrap: anywhere;
}

summary {
  cursor: pointer;
  font-weight: 500;
}

li {
  overflow-wrap: anywhere;
}
</style>
