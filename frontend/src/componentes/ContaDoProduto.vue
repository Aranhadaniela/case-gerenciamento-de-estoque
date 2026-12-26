<!-- Os passos do cálculo, com os números que a API devolve. Nenhuma conta é refeita aqui. -->
<script setup lang="ts">
import { computed } from 'vue'
import {
  formatarData,
  formatarDecimal,
  formatarReais,
  SEM_CALCULO,
} from '@/composables/formatos'
import { porData } from '@/composables/textosDaFicha'
import type { DetalheSku } from '@/tipos/api'

const props = defineProps<{ detalhe: DetalheSku }>()

const num = (v: number | null | undefined) => formatarDecimal(v ?? null)
/** 0,8 -> "80%" */
const porcento = (v: number | null | undefined) =>
  (v ?? null) === null ? SEM_CALCULO : `${formatarDecimal(v! * 100)}%`
const periodo = (inicio: string, fim: string) => `${formatarData(inicio)} a ${formatarData(fim)}`

const sugestoes = computed(() => porData(props.detalhe.sugestoes_compra))
function tituloDaConta(s: DetalheSku['sugestoes_compra'][number]) {
  const unidades = s.conta.quantidade_depois_do_arredondamento
  return `Para pedir até ${formatarData(s.data_limite)}: ${num(unidades)} ${unidades === 1 ? 'unidade' : 'unidades'}`
}

const abc = computed(() => props.detalhe.calculo.abc)
const demanda = computed(() => props.detalhe.calculo.demanda)
const prazo = computed(() => props.detalhe.calculo.lead_time)
const reserva = computed(() => props.detalhe.calculo.estoque_seguranca)
const ponto = computed(() => props.detalhe.calculo.ponto_pedido)

const fraseDaClasse = computed(
  () =>
    ({
      A: 'está entre os que mais trazem receita',
      B: 'traz uma parte intermediária da receita',
      C: 'está entre os que menos trazem receita',
    })[abc.value.classe],
)
</script>

<template>
  <details class="cartao">
    <summary>Ver como a conta foi feita</summary>
    <ol>
      <li>
        <h3>Classe ABC</h3>
        <p class="termo">Classe ABC: separa os produtos pelo peso de cada um na receita.</p>
        <p>Classe {{ abc.classe }}: este produto {{ fraseDaClasse }}.</p>
        <dl class="dados">
          <div><dt>Período olhado</dt><dd>{{ periodo(abc.janela_inicio, abc.janela_fim) }} ({{ abc.dias_janela }} dias)</dd></div>
          <div><dt>Receita deste produto</dt><dd>{{ formatarReais(abc.receita_do_sku) }}</dd></div>
          <div><dt>Receita de todos</dt><dd>{{ formatarReais(abc.receita_total) }}</dd></div>
          <div><dt>Receita dos produtos à frente dele</dt><dd>{{ porcento(abc.fracao_acumulada_antes) }}</dd></div>
          <div><dt>Classe A vai até</dt><dd>{{ porcento(abc.corte_a) }}</dd></div>
          <div><dt>Classe B vai até</dt><dd>{{ porcento(abc.corte_b) }}</dd></div>
        </dl>
      </li>

      <li>
        <h3>Demanda por dia</h3>
        <p class="termo">Demanda: quanto o produto vende, em média, em um dia normal.</p>
        <p v-if="demanda.sem_dados_demanda" class="aviso">
          Falta de dados: não houve nenhum dia normal para medir a venda.
        </p>
        <p v-else-if="demanda.pouco_historico" class="aviso">
          Pouco histórico: menos de {{ demanda.minimo_dias_validos }} dias normais. A média pode mudar bastante.
        </p>
        <p>Venda média por dia: {{ num(demanda.demanda_diaria) }}.</p>
        <dl class="dados">
          <div><dt>Período olhado</dt><dd>{{ periodo(demanda.janela_inicio, demanda.janela_fim) }}</dd></div>
          <div><dt>Dias no período</dt><dd>{{ demanda.dias_na_janela }}</dd></div>
          <div><dt>Dias normais usados</dt><dd>{{ demanda.dias_validos }}</dd></div>
          <div><dt>Unidades vendidas nesses dias</dt><dd>{{ num(demanda.unidades_nos_dias_validos) }}</dd></div>
          <div><dt>Variação da venda (desvio)</dt><dd>{{ num(demanda.desvio_demanda) }}</dd></div>
          <div><dt>Dias fora: faltou estoque</dt><dd>{{ demanda.dias_excluidos.ruptura }}</dd></div>
          <div><dt>Dias fora: campanha</dt><dd>{{ demanda.dias_excluidos.campanha }}</dd></div>
          <div><dt>Dias fora: estoque inconsistente</dt><dd>{{ demanda.dias_excluidos.ajustado }}</dd></div>
          <div><dt>Dias fora: sem leitura</dt><dd>{{ demanda.dias_excluidos.sem_leitura }}</dd></div>
        </dl>
        <p v-if="demanda.campanhas_na_janela.length">
          Campanhas no período:
          {{ demanda.campanhas_na_janela.map((c) => periodo(c.inicio, c.fim)).join('; ') }}.
        </p>
      </li>

      <li>
        <h3>Prazo de entrega</h3>
        <p class="termo">Prazo de entrega: os dias entre fazer o pedido e o produto chegar.</p>
        <p v-if="prazo.fonte === 'sem_dados'" class="aviso">
          Falta de dados: não há pedidos recebidos para saber o prazo.
        </p>
        <p v-else-if="prazo.fonte === 'fornecedor'" class="aviso">
          Prazo vindo do fornecedor: este produto tem poucos pedidos recebidos (menos de
          {{ prazo.minimo_pedidos_sku }}), então valem os pedidos do fornecedor.
        </p>
        <p>Prazo médio, em dias: {{ num(prazo.lead_time) }}.</p>
        <dl class="dados">
          <div><dt>Variação do prazo (desvio)</dt><dd>{{ num(prazo.desvio_lead_time) }}</dd></div>
          <div><dt>Pedidos recebidos deste produto</dt><dd>{{ prazo.pedidos_sku }}</dd></div>
          <div><dt>Pedidos recebidos do fornecedor</dt><dd>{{ prazo.pedidos_fornecedor }}</dd></div>
        </dl>
        <p v-if="prazo.lead_times_do_sku_dias?.length">
          Prazos dos pedidos deste produto, em dias: {{ prazo.lead_times_do_sku_dias.join(', ') }}.
        </p>
      </li>

      <li>
        <h3>Estoque de segurança</h3>
        <p class="termo">
          Estoque de segurança: a reserva para atrasos e dias de venda acima do normal.
        </p>
        <p>Reserva, em unidades: {{ num(reserva.estoque_seguranca) }}.</p>
        <dl class="dados">
          <div><dt>Nível de serviço (chance de não faltar)</dt><dd>{{ porcento(reserva.nivel_servico) }}</dd></div>
          <div><dt>Fator de segurança (z): quanto maior, mais reserva</dt><dd>{{ num(reserva.z) }}</dd></div>
          <div><dt>Venda por dia</dt><dd>{{ num(reserva.demanda_diaria) }}</dd></div>
          <div><dt>Variação da venda</dt><dd>{{ num(reserva.desvio_demanda) }}</dd></div>
          <div><dt>Prazo, em dias</dt><dd>{{ num(reserva.lead_time) }}</dd></div>
          <div><dt>Variação do prazo</dt><dd>{{ num(reserva.desvio_lead_time) }}</dd></div>
          <div><dt>Peso da variação da venda</dt><dd>{{ num(reserva.parte_demanda) }}</dd></div>
          <div><dt>Peso da variação do prazo</dt><dd>{{ num(reserva.parte_lead_time) }}</dd></div>
        </dl>
      </li>

      <li>
        <h3>Ponto de pedido</h3>
        <p class="termo">
          Ponto de pedido: quando o estoque, somado ao que está a caminho, chega a este número, é
          hora de pedir.
        </p>
        <p v-if="ponto.sem_ponto_porque === 'descontinuado'" class="aviso">
          Produto descontinuado: não tem ponto de pedido.
        </p>
        <p v-else-if="ponto.sem_ponto_porque === 'sem_dados'" class="aviso">
          Falta de dados para o ponto de pedido.
        </p>
        <p>Ponto de pedido, em unidades: {{ num(ponto.ponto_pedido) }}.</p>
        <dl class="dados">
          <div><dt>Venda por dia</dt><dd>{{ num(ponto.demanda_diaria) }}</dd></div>
          <div><dt>Prazo, em dias</dt><dd>{{ num(ponto.lead_time) }}</dd></div>
          <div><dt>Estoque de segurança</dt><dd>{{ num(ponto.estoque_seguranca) }}</dd></div>
          <div><dt>Estoque mais pedidos a caminho</dt><dd>{{ num(detalhe.situacao_estoque.posicao) }}</dd></div>
        </dl>
      </li>

      <li v-if="detalhe.sugestoes_compra.length">
        <h3>Quantidade sugerida</h3>
        <p class="termo">Lote: o menor tanto que se compra de uma vez. As compras são múltiplos dele.</p>
        <!-- A primeira conta fica à mostra; as outras, recolhidas sob o mesmo título. -->
        <component
          :is="i === 0 ? 'div' : 'details'"
          v-for="(s, i) in sugestoes"
          :key="`${s.data_limite}|${i}`"
          class="uma-conta"
        >
          <component :is="i === 0 ? 'p' : 'summary'">{{ tituloDaConta(s) }}</component>
          <dl class="dados">
            <div><dt>Estoque mais pedidos a caminho, no dia</dt><dd>{{ num(s.conta.posicao) }}</dd></div>
            <div><dt>Ponto de pedido do dia</dt><dd>{{ num(s.conta.ponto_pedido_do_dia) }}</dd></div>
            <div><dt>Prazo usado, em dias</dt><dd>{{ s.conta.lead_time_dias }}</dd></div>
            <div><dt>Intervalo de revisão, em dias</dt><dd>{{ s.conta.revisao_dias }}</dd></div>
            <div><dt>Venda prevista no prazo</dt><dd>{{ num(s.conta.demanda_lead_time) }}</dd></div>
            <div><dt>Venda prevista no prazo e na revisão</dt><dd>{{ num(s.conta.demanda_lead_time_mais_revisao) }}</dd></div>
            <div><dt>Estoque de segurança</dt><dd>{{ num(s.conta.estoque_seguranca) }}</dd></div>
            <div><dt>Necessidade antes de arredondar</dt><dd>{{ num(s.conta.quantidade_antes_do_arredondamento) }}</dd></div>
            <div><dt>Lote, em unidades</dt><dd>{{ num(s.conta.lote) }}</dd></div>
            <div><dt>Pedido mínimo</dt><dd>{{ num(s.conta.pedido_minimo) }} ({{ s.conta.unidade_compra }})</dd></div>
          </dl>
        </component>
      </li>
    </ol>
  </details>
</template>

<style scoped>
summary {
  cursor: pointer;
  font-weight: 600;
}

.uma-conta {
  margin-top: 0.75rem;
}

ol {
  padding-left: 1.25rem;
}

li {
  margin-top: 1rem;
  overflow-wrap: anywhere;
}

.termo {
  font-size: 0.875rem;
}
</style>
