<!-- O que vem depois dos pedidos: compras seguradas, nível recomendado e os passos do agente. -->
<script setup lang="ts">
import { shallowRef } from 'vue'
import { RouterLink } from 'vue-router'
import { buscarProdutos } from '@/api/sku'
import { formatarData, formatarNumero, formatarReais } from '@/composables/formatos'
import { textoDaFerramenta, textoDasSeguradas, textoDoPasso } from '@/composables/textosDoAgente'
import { nomeDosNiveis } from '@/composables/textosDoSimulador'
import type { NiveisServico, RodadaDoAgente } from '@/tipos/api'

defineProps<{ rodada: RodadaDoAgente }>()

const nomeDe = (niveis: object) => nomeDosNiveis(niveis as NiveisServico)
const emUsoDe = (r: NonNullable<RodadaDoAgente['recomendacao']>) =>
  r.niveis_em_uso ?? (r.em_uso ? r.niveis : null)

const noMeioDaFrase = (niveis: object) =>
  nomeDosNiveis(niveis as NiveisServico).replace(/^Por/, 'por')

// Os nomes dos produtos, buscados só quando os passos são abertos. Sem eles, ficam os códigos.
const nomes = shallowRef<ReadonlyMap<string, string>>(new Map())
let buscados = false
async function buscarNomes() {
  if (buscados) return
  buscados = true
  try {
    nomes.value = new Map((await buscarProdutos()).map((p) => [p.sku, p.descricao]))
  } catch {
    buscados = false // abrir de novo tenta outra vez
  }
}
</script>

<template>
  <section v-if="rodada.status === 'concluida' || rodada.recomendacao" class="cartao" aria-labelledby="titulo-nivel">
    <h2 id="titulo-nivel">Nível de serviço recomendado pelo agente</h2>
    <template v-if="rodada.recomendacao">
      <p>
        <strong v-if="rodada.recomendacao.em_uso">Manter o atual</strong>
        <strong v-else>Mudar para {{ nomeDe(rodada.recomendacao.niveis) }}</strong>
      </p>
      <!-- Escrito pela tela, com os níveis: não depende do que a IA disse. Rodadas antigas não têm o
           nível em uso, a não ser quando a escolha foi mantê-lo. -->
      <p v-if="emUsoDe(rodada.recomendacao)">
        Nível em uso na hora da preparação: {{ nomeDe(emUsoDe(rodada.recomendacao)!) }}.
      </p>
      <p>Nível escolhido pelo agente: {{ nomeDe(rodada.recomendacao.niveis) }}.</p>
      <p v-if="rodada.recomendacao.niveis_do_simulador">
        O Simulador indica {{ noMeioDaFrase(rodada.recomendacao.niveis_do_simulador) }}, pelo maior
        ganho líquido.
      </p>
      <template v-if="rodada.recomendacao.comparacao_com_o_simulador?.length">
        <p><span class="ia">Calculado pelo app</span></p>
        <p v-for="linha in rodada.recomendacao.comparacao_com_o_simulador" :key="linha">
          {{ linha }}
        </p>
      </template>
      <p>
        <span class="ia">{{
          rodada.recomendacao.justificativa_do_app ? 'Calculado pelo app' : 'Opinião da IA'
        }}</span>
      </p>
      <p class="livre">{{ rodada.recomendacao.justificativa }}</p>
      <p>
        Isto não muda nada sozinho. O Simulador usa só o maior ganho estimado; o agente é uma IA que
        vê os mesmos cenários, com o efeito nas compras, e pode recomendar outro.
      </p>
    </template>
    <p v-else>O agente não recomendou um nível de serviço nesta preparação.</p>
    <RouterLink to="/simulador">Comparar no Simulador</RouterLink>
  </section>

  <details v-if="rodada.seguradas.length" class="cartao">
    <summary>{{ textoDasSeguradas(rodada.seguradas.length) }}</summary>
    <ul class="seguradas">
      <li v-for="s in rodada.seguradas" :key="s.id">
        <dl class="dados">
          <div>
            <dt>Produto</dt>
            <dd>
              <RouterLink
                :to="{ name: 'ficha', params: { sku: s.sku }, query: { de: 'preparar-pedidos' } }"
              >
                {{ s.sku }}
              </RouterLink>
            </dd>
          </div>
          <div><dt>Comprado de</dt><dd>Fornecedor {{ s.fornecedor }}</dd></div>
          <div><dt>Valor</dt><dd>{{ formatarReais(s.valor) }}</dd></div>
          <div><dt>Pedir até</dt><dd>{{ formatarData(s.data_limite) }}</dd></div>
        </dl>
        <p class="livre"><span class="ia">Texto da IA</span> {{ s.motivo }}</p>
      </li>
    </ul>
  </details>

  <details class="cartao" @toggle="buscarNomes">
    <summary>Como o agente chegou aqui</summary>
    <p>
      Modelo: {{ rodada.modelo }}. Chamadas ao modelo: {{ formatarNumero(rodada.chamadas) }}.
    </p>
    <ol>
      <li v-for="(passo, i) in rodada.passos" :key="i" class="livre">
        <strong>{{ textoDaFerramenta(passo.ferramenta) }}</strong><template v-if="!passo.ok">
          (não deu certo)</template
        >: {{ textoDoPasso(passo.resumo, nomes) }}
      </li>
    </ol>
  </details>
</template>

<style scoped>
h2 {
  margin-top: 0;
}

summary {
  cursor: pointer;
  font-weight: 500;
}

.seguradas {
  padding: 0;
  list-style: none;
}

p,
li {
  overflow-wrap: anywhere;
}
</style>
