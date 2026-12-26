<script setup lang="ts">
import { computed, useTemplateRef, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { buscarSku, type Periodo } from '@/api/sku'
import AjudaTermo from '@/componentes/AjudaTermo.vue'
import ContaDoProduto from '@/componentes/ContaDoProduto.vue'
import EstadoConsulta from '@/componentes/EstadoConsulta.vue'
import GraficoEstoque from '@/componentes/GraficoEstoque.vue'
import SeletorDePeriodo from '@/componentes/SeletorDePeriodo.vue'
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

// O lugar onde a pessoa estava na tela de origem veio no endereço: volta com o link.
const origem = computed(() => origemDaFicha(rota.query))
const voltar = computed(() => ({ path: origem.value.caminho, query: origem.value.consulta }))

// A API não aceita "/" no código: o endereço deixa de ser o de um produto.
const comBarra = sku.includes('/')
const naoExiste = computed(() => erro.value?.codigo === 'sku_nao_encontrado')
</script>

<template>
  <div ref="pagina">
    <template v-if="!dados && (naoExiste || (comBarra && erro?.codigo === 'nao_encontrado'))">
      <h1 tabindex="-1">
        {{ naoExiste ? 'Não encontramos este produto' : 'Não é possível abrir este produto' }}
      </h1>
      <p><RouterLink :to="voltar">Voltar para {{ origem.nome }}</RouterLink></p>
      <p v-if="!naoExiste">O servidor ainda não aceita códigos com barra ("/") na ficha.</p>
      <RouterLink class="botao" :to="origem.caminho">Ir para {{ origem.nome }}</RouterLink>
    </template>

    <template v-else-if="!dados">
      <h1 tabindex="-1">Ficha do produto</h1>
      <p><RouterLink :to="voltar">Voltar para {{ origem.nome }}</RouterLink></p>
      <EstadoConsulta :erro="erro" :carregando="carregando" @tentar="tentarDeNovo" />
    </template>

    <template v-else>
      <h1 tabindex="-1">{{ dados.cadastro.descricao }}</h1>
      <p>Como está este produto? Confira o estoque e as compras sugeridas.</p>
      <p><RouterLink :to="voltar">Voltar para {{ origem.nome }}</RouterLink></p>
      <dl class="dados cadastro">
        <div><dt>Código</dt><dd>{{ dados.cadastro.sku }}</dd></div>
        <div><dt>Marca</dt><dd>{{ dados.cadastro.marca }}</dd></div>
        <div><dt>Categoria</dt><dd>{{ dados.cadastro.categoria }}</dd></div>
        <div><dt>Comprado de</dt><dd>Fornecedor {{ dados.cadastro.fornecedor }}</dd></div>
        <div>
          <dt><AjudaTermo termo="abc"><span>Classe ABC</span></AjudaTermo></dt>
          <dd>{{ dados.calculo.abc.classe }}</dd>
        </div>
        <div><dt>Status</dt><dd>{{ dados.cadastro.status === 'ativo' ? 'Ativo' : 'Descontinuado' }}</dd></div>
      </dl>

      <SituacaoDoProduto :detalhe="dados" />
      <section class="cartao" aria-labelledby="titulo-grafico">
        <h2 id="titulo-grafico">Estoque por dia</h2>
        <SeletorDePeriodo :periodo="periodo" rotulo="Período do gráfico" @escolher="escolher" />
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

      <SugestoesDoProduto
        :sugestoes="dados.sugestoes_compra"
        :descontinuado="dados.cadastro.status === 'descontinuado'"
      />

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

@media (max-width: 30rem) {
  .cadastro {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
