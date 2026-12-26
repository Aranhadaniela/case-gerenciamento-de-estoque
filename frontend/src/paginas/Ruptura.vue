<script setup lang="ts">
import { computed, useTemplateRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { buscarRupturas } from '@/api/rupturas'
import EstadoConsulta from '@/componentes/EstadoConsulta.vue'
import ListaRupturas from '@/componentes/ListaRupturas.vue'
import SeletorDePeriodo from '@/componentes/SeletorDePeriodo.vue'
import { formatarReais, SEM_CALCULO } from '@/composables/formatos'
import { avisoDeDias, perdaIncalculavel, textoDoTotal } from '@/composables/textosDaRuptura'
import { useAbaNoEndereco } from '@/composables/useAbaNoEndereco'
import { useConsulta } from '@/composables/useConsulta'
import type { Rupturas } from '@/tipos/api'

type Periodo = Rupturas['periodo']

const rota = useRoute()
// Valor desconhecido no endereço cai no primeiro: 90 dias.
const { ativa: periodo, limites } = useAbaNoEndereco<Periodo>(
  { '90d': 50, historico: 50 },
  'periodo',
)

const pagina = useTemplateRef('pagina')
const { dados, erro, carregando, carregar, tentarDeNovo } = useConsulta(
  (sinal) => buscarRupturas(periodo.value, sinal),
  pagina,
)
watch(periodo, () => {
  if (rota.path === '/ruptura') void carregar()
})

// Os números só aparecem se forem do período escolhido.
const atual = computed(() => (dados.value?.periodo === periodo.value ? dados.value : null))
</script>

<template>
  <div ref="pagina">
    <h1 tabindex="-1">Falta de estoque (ruptura)</h1>
    <p>Onde faltou produto? Veja o que se deixou de vender.</p>
    <p>Ruptura é quando o estoque zera e o produto deixa de ser vendido.</p>
    <SeletorDePeriodo :periodo="periodo" rotulo="Período" @escolher="periodo = $event" />

    <EstadoConsulta v-if="!atual" :erro="erro" :carregando="carregando" @tentar="tentarDeNovo" />
    <template v-else>
      <p v-if="!atual.totais.skus" class="cartao">Nenhum produto ficou em falta neste período.</p>
      <section v-else class="cartao" aria-labelledby="titulo-perda">
        <h2 id="titulo-perda">Receita perdida estimada</h2>
        <p class="destaque">
          {{ perdaIncalculavel(atual.totais) ? SEM_CALCULO : formatarReais(atual.totais.receita_perdida) }}
        </p>
        <p v-if="avisoDeDias(atual.totais)" class="alerta">
          {{ avisoDeDias(atual.totais)
          }}{{ perdaIncalculavel(atual.totais) ? '.' : ': o valor não inclui esses dias.' }}
        </p>
        <p>
          Margem perdida estimada (lucro que deixou de entrar):
          <strong>
            {{ perdaIncalculavel(atual.totais) ? SEM_CALCULO : formatarReais(atual.totais.margem_perdida) }}
          </strong>
        </p>
        <p>{{ textoDoTotal(atual.totais.skus, atual.totais.dias_ruptura) }}</p>
      </section>

      <details class="cartao">
        <summary>Como a estimativa é feita</summary>
        <p>
          Para cada dia em falta, o app usa a média de vendas dos 28 dias antes e depois em que havia
          estoque e não era campanha, e desconta o que ainda se vendeu no dia. Com menos de 7 dias
          assim, o dia fica sem estimativa e não entra nas perdas. Dias de campanha usam a venda
          normal, então o valor pode ficar abaixo do real.
        </p>
        <p>Só produtos ativos entram.</p>
      </details>

      <ListaRupturas
        v-if="atual.itens.length"
        v-model:limite="limites[periodo]"
        :itens="atual.itens"
      />
    </template>
  </div>
</template>

<style scoped>
h2 {
  margin-top: 0;
}

.destaque {
  margin: 0;
  font-size: 1.75rem;
  font-weight: 700;
  overflow-wrap: anywhere;
}

.alerta {
  font-size: 0.875rem;
  color: var(--cor-aviso-texto);
}

summary {
  cursor: pointer;
  font-weight: 500;
}
</style>
