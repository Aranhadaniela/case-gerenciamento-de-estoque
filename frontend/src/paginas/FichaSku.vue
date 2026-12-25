<script setup lang="ts">
import { computed, useTemplateRef, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { buscarSku, type Periodo } from '@/api/sku'
import ContaDoProduto from '@/componentes/ContaDoProduto.vue'
import EstadoConsulta from '@/componentes/EstadoConsulta.vue'
import GraficoEstoque from '@/componentes/GraficoEstoque.vue'
import SituacaoDoProduto from '@/componentes/SituacaoDoProduto.vue'
import SugestoesDoProduto from '@/componentes/SugestoesDoProduto.vue'
import { resumoDaSerie } from '@/composables/serieDoGrafico'
import { useConsulta } from '@/composables/useConsulta'
import { origemDaFicha } from '@/rotas'

const rota = useRoute()
const roteador = useRouter()
// Fixo: trocar de SKU monta outra ficha (ver App.vue).
const sku = String(rota.params.sku)
const periodo = computed<Periodo>(() => (rota.query.periodo === 'historico' ? 'historico' : '90d'))
const PERIODOS: [Periodo, string][] = [
  ['90d', 'Últimos 90 dias'],
  ['historico', 'Todo o histórico'],
]

const pagina = useTemplateRef('pagina')
const { dados, erro, carregando, carregar, tentarDeNovo } = useConsulta(
  (sinal) => buscarSku(sku, periodo.value, sinal),
  pagina,
)
watch(periodo, () => {
  // Ao sair da tela a consulta do endereço muda, mas o SKU não vale mais.
  if (rota.name === 'ficha') void carregar()
})

function escolher(novo: Periodo) {
  void roteador.replace({ query: { ...rota.query, periodo: novo === '90d' ? undefined : novo } })
}

// A aba e as linhas da tela de origem vieram no endereço: voltam com o link.
const origem = computed(() => origemDaFicha(rota.query))
const voltar = computed(() => ({
  path: origem.value.caminho,
  query: { ...rota.query, periodo: undefined, de: undefined },
}))

// A API não aceita "/" no código: o endereço deixa de ser o de um produto.
const comBarra = sku.includes('/')
const naoExiste = computed(() => erro.value?.codigo === 'sku_nao_encontrado')
</script>

<template>
  <div ref="pagina">
    <p><RouterLink :to="voltar">Voltar para {{ origem.nome }}</RouterLink></p>

    <template v-if="!dados && (naoExiste || (comBarra && erro?.codigo === 'nao_encontrado'))">
      <h1 tabindex="-1">
        {{ naoExiste ? 'Não encontramos este produto' : 'Não é possível abrir este produto' }}
      </h1>
      <p v-if="!naoExiste">O servidor ainda não aceita códigos com barra ("/") na ficha.</p>
      <RouterLink class="botao" :to="origem.caminho">Ir para {{ origem.nome }}</RouterLink>
    </template>

    <template v-else-if="!dados">
      <h1 tabindex="-1">Ficha do produto</h1>
      <EstadoConsulta :erro="erro" :carregando="carregando" @tentar="tentarDeNovo" />
    </template>

    <template v-else>
      <h1 tabindex="-1">{{ dados.cadastro.descricao }}</h1>
      <dl class="dados">
        <div><dt>Código</dt><dd>{{ dados.cadastro.sku }}</dd></div>
        <div><dt>Marca</dt><dd>{{ dados.cadastro.marca }}</dd></div>
        <div><dt>Categoria</dt><dd>{{ dados.cadastro.categoria }}</dd></div>
        <div><dt>Fornecedor</dt><dd>{{ dados.cadastro.fornecedor }}</dd></div>
        <div><dt>Classe ABC</dt><dd>{{ dados.calculo.abc.classe }}</dd></div>
        <div><dt>Status</dt><dd>{{ dados.cadastro.status === 'ativo' ? 'Ativo' : 'Descontinuado' }}</dd></div>
      </dl>

      <SituacaoDoProduto :detalhe="dados" />
      <SugestoesDoProduto
        :sugestoes="dados.sugestoes_compra"
        :descontinuado="dados.cadastro.status === 'descontinuado'"
      />

      <section class="cartao" aria-labelledby="titulo-grafico">
        <h2 id="titulo-grafico">Estoque por dia</h2>
        <div class="botoes" role="group" aria-label="Período do gráfico">
          <button
            v-for="[id, nome] in PERIODOS"
            :key="id"
            type="button"
            :class="{ secundario: periodo !== id }"
            :aria-pressed="periodo === id"
            @click="escolher(id)"
          >
            {{ nome }}
          </button>
        </div>
        <!-- Outro período ainda não chegou, ou falhou: o gráfico anterior continua, com o aviso. -->
        <EstadoConsulta
          v-if="erro || dados.periodo_serie !== periodo"
          :erro="erro"
          :carregando="carregando"
          @tentar="carregar"
        />
        <GraficoEstoque v-if="dados.serie_diaria.length" :dias="dados.serie_diaria" />
        <p class="resumo">{{ resumoDaSerie(dados.serie_diaria) }}</p>
      </section>

      <ContaDoProduto :detalhe="dados" />
    </template>
  </div>
</template>

<style scoped>
h1 {
  overflow-wrap: anywhere;
}

h2 {
  margin-top: 0;
}
</style>
