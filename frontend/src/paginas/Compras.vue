<script setup lang="ts">
import { nextTick, useTemplateRef } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { buscarCompras } from '@/api/compras'
import AbasCompras from '@/componentes/AbasCompras.vue'
import EstadoConsulta from '@/componentes/EstadoConsulta.vue'
import { formatarNumero, formatarReais } from '@/composables/formatos'
import { textoDosAprovadosAntes, textoSemAvaliacao } from '@/composables/textosDeCompras'
import { useBaixarPlanilha } from '@/composables/useBaixarPlanilha'
import { useConsulta } from '@/composables/useConsulta'

const rota = useRoute()
const pagina = useTemplateRef('pagina')
const botao = useTemplateRef('botao')
const { dados, erro, carregando, tentarDeNovo } = useConsulta(buscarCompras, pagina)
const { baixando, mensagemDeErro, baixar } = useBaixarPlanilha()

async function aoBaixar() {
  await baixar()
  await nextTick()
  // Desligado, o botão perdeu o foco (um segundo clique o leva ao conteúdo, em volta dele).
  // Só volta se a pessoa não foi para outro lugar.
  if (document.activeElement?.contains(botao.value)) botao.value?.focus()
}
</script>

<template>
  <div ref="pagina">
    <h1 tabindex="-1">Compras</h1>
    <p>O que comprar e até quando? Comece por “Pedir agora”.</p>
    <EstadoConsulta v-if="!dados" :erro="erro" :carregando="carregando" @tentar="tentarDeNovo" />
    <template v-else>
      <p class="resumo">
        As compras sugeridas usam {{ formatarReais(dados.totais.valor_usado) }} do orçamento de
        {{ formatarReais(dados.totais.orcamento ?? null) }}. Sobram
        {{ formatarReais(dados.totais.saldo ?? null) }}.
      </p>

      <div class="planilha">
        <button ref="botao" type="button" class="secundario" :disabled="baixando" @click="aoBaixar">
          {{ baixando ? 'Preparando planilha...' : 'Baixar planilha' }}
        </button>
        <span>A planilha traz o plano completo.</span>
      </div>
      <p v-if="mensagemDeErro" class="aviso" role="alert">
        <strong>Erro:</strong> {{ mensagemDeErro }}
      </p>

      <p v-if="dados.pedidos_aprovados_antes_da_mudanca" class="aviso">
        {{ textoDosAprovadosAntes(dados.pedidos_aprovados_antes_da_mudanca) }}
        <RouterLink to="/preparar-pedidos">Ver em Preparar pedidos</RouterLink>
      </p>

      <AbasCompras :compras="dados" />

      <details v-if="dados.nao_avaliados.length" class="cartao">
        <summary>
          {{
            dados.nao_avaliados.length === 1
              ? '1 produto não pôde ser avaliado'
              : `${formatarNumero(dados.nao_avaliados.length)} produtos não puderam ser avaliados`
          }}
        </summary>
        <ul>
          <li v-for="p in dados.nao_avaliados" :key="p.sku">
            <strong>
              <RouterLink :to="{ name: 'ficha', params: { sku: p.sku }, query: rota.query }">
                {{ p.descricao }}
              </RouterLink>
            </strong>
            ({{ p.sku }}): {{ textoSemAvaliacao(p.motivos) }}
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

.planilha {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 0.75rem;
  margin-block: 1rem;
}

.planilha span {
  font-size: 0.875rem;
}

summary {
  cursor: pointer;
  font-weight: 500;
}

li {
  overflow-wrap: anywhere;
}
</style>
