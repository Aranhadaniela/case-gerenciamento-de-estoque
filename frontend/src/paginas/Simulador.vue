<script setup lang="ts">
import { computed, nextTick, ref, shallowRef, useTemplateRef } from 'vue'
import { RouterLink } from 'vue-router'
import { buscarSimulador } from '@/api/simulador'
import AjudaTermo from '@/componentes/AjudaTermo.vue'
import ConfirmarNivel from '@/componentes/ConfirmarNivel.vue'
import EstadoConsulta from '@/componentes/EstadoConsulta.vue'
import TabelaCenarios from '@/componentes/TabelaCenarios.vue'
import {
  linhasDe,
  porcento,
  textoDaMargem,
  textoDoCapital,
  type Linha,
} from '@/composables/textosDoSimulador'
import { useAplicarNivel } from '@/composables/useAplicarNivel'
import { useConsulta } from '@/composables/useConsulta'

const pagina = useTemplateRef('pagina')
const { dados, erro, carregando, carregar, tentarDeNovo } = useConsulta(buscarSimulador, pagina)
const { enviando, falha, aplicar } = useAplicarNivel()

const linhas = computed(() => (dados.value ? linhasDe(dados.value) : []))
const emUso = computed(() => linhas.value.find((l) => l.emUso))
const base = computed(() => linhas.value.find((l) => l.base))
const recomendada = computed(() => linhas.value.find((l) => l.recomendado))

const titulo = computed(() => {
  const linha = recomendada.value
  if (!linha) return ''
  const { A, B, C } = linha.cenario.niveis
  // Por classe só existe em uso: o recomendado, então, é manter.
  if (A !== B || B !== C) return `Recomendado: manter o nível em uso. ${linha.nome}.`
  return `Recomendado: ${porcento(A)} para todos os produtos.`
})

// ---- aplicar
const escolhida = shallowRef<Linha | null>(null)
const salvo = ref('') // nome do nível gravado agora há pouco
const antiga = ref(false) // gravou, e a simulação na tela ainda é a de antes
const confirmacao = useTemplateRef('confirmacao')
let botaoDeOrigem: HTMLElement | null = null

function escolher(linha: Linha) {
  botaoDeOrigem = document.activeElement as HTMLElement | null
  falha.value = null
  salvo.value = ''
  escolhida.value = linha
}

async function cancelar() {
  escolhida.value = null
  falha.value = null
  await nextTick()
  botaoDeOrigem?.focus()
}

async function confirmar() {
  const linha = escolhida.value
  if (!linha || !(await aplicar(linha.cenario.niveis))) return
  escolhida.value = null
  salvo.value = linha.nome
  antiga.value = true
  await refazer()
}

async function refazer() {
  await carregar()
  if (!erro.value) antiga.value = false
  await nextTick()
  confirmacao.value?.focus()
}
</script>

<template>
  <div ref="pagina">
    <h1 tabindex="-1">Simulador</h1>
    <p>Qual nível de serviço adotar? Compare os cenários e, se quiser, use um deles.</p>
    <p>Nível de serviço é a chance de não faltar produto até a próxima entrega chegar.</p>

    <div v-if="salvo" ref="confirmacao" class="cartao" role="status" tabindex="-1">
      <p><strong>Nível salvo: {{ salvo }}.</strong></p>
      <p v-if="antiga && erro">Não foi possível refazer a simulação. O nível continua salvo.</p>
      <p v-else-if="!antiga">A simulação foi refeita.</p>
      <RouterLink class="botao secundario" to="/compras">Ver as compras</RouterLink>
    </div>

    <!-- Depois de gravar, os números antigos saem: a marca "Em uso" estaria errada. -->
    <EstadoConsulta
      v-if="!dados || antiga"
      :erro="erro"
      :carregando="carregando"
      @tentar="antiga ? refazer() : tentarDeNovo()"
    />
    <template v-else>
      <p v-if="!dados.skus_avaliados" class="cartao">
        Não há dados suficientes para comparar os níveis: nenhum produto pôde ser avaliado.
      </p>
      <template v-else>
        <section v-if="recomendada" class="cartao" aria-labelledby="titulo-recomendacao">
          <h2 id="titulo-recomendacao">{{ titulo }}</h2>
          <p v-if="recomendada.emUso">É o nível em uso: não há o que mudar.</p>
          <p v-else>
            {{ textoDoCapital(recomendada.cenario.total.diferenca_vs_em_uso.capital) }}
            {{
              textoDaMargem(
                emUso?.cenario.total.margem_perdida_ano ?? null,
                recomendada.cenario.total.margem_perdida_ano,
              )
            }}
          </p>
          <p v-if="recomendada.base">
            Nenhum dos outros cenários comparados teve ganho estimado maior.
          </p>
          <p v-else>
            É o cenário com o maior ganho estimado entre os comparados, já descontado o custo de
            manter o estoque extra.
          </p>
          <button
            v-if="!recomendada.emUso"
            type="button"
            :disabled="enviando"
            @click="escolher(recomendada)"
          >
            Usar este nível
          </button>
        </section>

        <ConfirmarNivel
          v-if="escolhida && emUso"
          :key="escolhida.cenario.id"
          :atuais="emUso.cenario.niveis"
          :novos="escolhida.cenario.niveis"
          :enviando="enviando"
          :falha="falha"
          @confirmar="confirmar"
          @cancelar="cancelar"
        />

        <AjudaTermo termo="seguranca">
          <h2>Comparação</h2>
        </AjudaTermo>
        <p>
          Ganho estimado por ano: comparado com {{ base?.nome }}, já descontado o custo extra.
        </p>
        <TabelaCenarios :linhas="linhas" :ocupado="enviando" @usar="escolher" />
        <p>O capital é só o do estoque de segurança, não o do estoque todo.</p>
      </template>

      <details class="cartao">
        <summary>Como a simulação é feita</summary>
        <ul>
          <li v-for="premissa in dados.premissas" :key="premissa.codigo">{{ premissa.mensagem }}</li>
          <li>{{ dados.observacao }}</li>
        </ul>
      </details>
    </template>
  </div>
</template>

<style scoped>
.cartao h2 {
  margin-top: 0;
}

summary {
  cursor: pointer;
  font-weight: 500;
}
</style>
