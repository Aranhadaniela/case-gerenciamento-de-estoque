<!-- Como está o produto hoje. -->
<script setup lang="ts">
import { computed } from 'vue'
import {
  formatarData,
  formatarDecimal,
  formatarNumero,
  formatarReais,
  SEM_CALCULO,
} from '@/composables/formatos'
import { textoDaDecisao, textoDoParado } from '@/composables/textosDaFicha'
import type { DetalheSku } from '@/tipos/api'

const props = defineProps<{ detalhe: DetalheSku }>()
const s = computed(() => props.detalhe.situacao_estoque)

const frase = computed(() => {
  const { estoque_atual: atual, cobertura_dias: dias } = s.value
  if (atual === null || atual === undefined) return `Estoque atual: ${SEM_CALCULO}.`
  if (atual === 0) return 'Sem estoque.'
  const quanto = atual === 1 ? '1 unidade em estoque' : `${formatarNumero(atual)} unidades em estoque`
  if (dias !== null && dias !== undefined) {
    if (dias < 1) return `${quanto}, o bastante para menos de 1 dia.`
    const n = Math.round(dias)
    return `${quanto}, o bastante para cerca de ${n === 1 ? '1 dia' : `${formatarNumero(n)} dias`}.`
  }
  if (props.detalhe.calculo.demanda.demanda_diaria === 0) {
    return `${quanto}. Não houve venda no período, então não dá para dizer quantos dias dura.`
  }
  return `${quanto}. Por quantos dias dura: ${SEM_CALCULO}.`
})

// Para cima: não se compra uma fração. A conta detalhada mostra o valor exato.
const ponto = computed(() => {
  const exato = s.value.ponto_pedido ?? null
  return exato === null ? null : Math.ceil(exato - 1e-9)
})

// Sem leitura de estoque, a API manda capital 0: não é zero, é desconhecido.
const capital = computed(() =>
  formatarReais((s.value.estoque_atual ?? null) === null ? null : s.value.capital),
)
</script>

<template>
  <section class="cartao" aria-labelledby="titulo-situacao">
    <h2 id="titulo-situacao">Situação do estoque</h2>
    <p class="frase">{{ frase }}</p>
    <dl class="dados">
      <div>
        <dt>Ponto de pedido</dt>
        <dd>
          {{ ponto === null ? SEM_CALCULO : `${formatarNumero(ponto)} un` }}
        </dd>
        <dd class="nota">Com o estoque e o que está a caminho neste número, é hora de comprar.</dd>
      </div>
      <div>
        <dt>Unidades em pedidos abertos</dt>
        <dd>{{ formatarDecimal(s.unidades_em_aberto) }}</dd>
      </div>
      <div>
        <dt>Capital em estoque</dt>
        <dd>{{ capital }}</dd>
      </div>
      <div>
        <dt>Última venda</dt>
        <dd>{{ s.ultima_venda ? formatarData(s.ultima_venda) : 'nenhuma venda registrada' }}</dd>
      </div>
    </dl>

    <div v-if="s.situacao === 'parado'" class="aviso parado">
      <p><strong>Produto parado.</strong> {{ textoDoParado(s.motivo_parado ?? null) }}</p>
      <p>Decisão: {{ textoDaDecisao(s.decisao ?? null) }}</p>
      <p v-if="s.observacao_decisao">Observação: {{ s.observacao_decisao }}</p>
      <p class="nota">A decisão é tomada na tela Estoque parado.</p>
    </div>
  </section>
</template>

<style scoped>
h2 {
  margin-top: 0;
}

.frase {
  margin-top: 0;
  font-size: 1.25rem;
  font-weight: 700;
}

.parado {
  margin-bottom: 0;
  overflow-wrap: anywhere;
}

.parado p {
  margin: 0.25rem 0;
}

.nota {
  font-size: 0.875rem;
  font-weight: 400;
}
</style>
