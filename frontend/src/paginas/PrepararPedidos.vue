<script setup lang="ts">
import { computed, nextTick, onUnmounted, ref, useTemplateRef, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { buscarUltimaRodada, decidirRascunho } from '@/api/agente'
import { comoErroApi } from '@/api/cliente'
import CartaoRascunho from '@/componentes/CartaoRascunho.vue'
import ConfirmarEnvio from '@/componentes/ConfirmarEnvio.vue'
import DetalhesDaRodada from '@/componentes/DetalhesDaRodada.vue'
import DialogoSair from '@/componentes/DialogoSair.vue'
import EstadoConsulta from '@/componentes/EstadoConsulta.vue'
import { formatarDataHora } from '@/composables/formatos'
import { textoAoDecidir, textoAoRodar, textoDaSituacaoDoRascunho } from '@/composables/textosDoAgente'
import { useConsulta } from '@/composables/useConsulta'
import { useRodada } from '@/composables/useRodada'
import { useSaidaSemSalvar } from '@/composables/useSaidaSemSalvar'
import { useSituacao } from '@/composables/useSituacao'
import type { Rascunho } from '@/tipos/api'

const roteador = useRouter()
const { situacao, atualizar: atualizarSituacao } = useSituacao()
const pagina = useTemplateRef('pagina')
// Embrulhada: null é uma resposta ("nunca rodou"), e não "ainda não chegou".
const { dados, erro, carregando, carregar, tentarDeNovo } = useConsulta(
  async (sinal) => ({ rodada: await buscarUltimaRodada(sinal) }),
  pagina,
)
const rodada = computed(() => dados.value?.rodada ?? null)

const agente = computed(() => situacao.value?.agente)
const podeRodar = computed(() => !!agente.value?.configurado && agente.value.liberado)

const temPendentes = computed(
  () =>
    !!rodada.value &&
    (rodada.value.pendentes_anteriores.length > 0 ||
      rodada.value.rascunhos.some((r) => r.status === 'pendente')),
)

// ---- preparar
const { emAndamento, conferindo, falha, recente, preparar, conferir, esquecer } = useRodada()
const confirmando = ref(false)
const anuncio = ref('')
const botaoPreparar = useTemplateRef('botaoPreparar')
const tituloDoResultado = useTemplateRef('tituloDoResultado')
const textoDoAnuncio = useTemplateRef('textoDoAnuncio')
const { perguntando, decidir: decidirSaida } = useSaidaSemSalvar(emAndamento)
onUnmounted(esquecer)

function abrirConfirmacao() {
  anuncio.value = ''
  confirmando.value = true
}

async function cancelar() {
  confirmando.value = false
  await nextTick()
  botaoPreparar.value?.focus()
}

async function enviar() {
  await preparar(rodada.value?.id ?? null)
  confirmando.value = false
}

// A resposta pode chegar com a tela reaberta: por isso ela é observada, e não só esperada.
watch(recente, async (nova) => {
  if (!nova) return
  dados.value = { rodada: nova }
  erro.value = null
  falhaDaDecisao.value = null
  anuncio.value = nova.status === 'concluida' ? 'Pedidos preparados.' : 'A preparação não terminou.'
  await nextTick()
  tituloDoResultado.value?.focus()
})

watch(falha, async (f) => {
  if (f?.tipo !== 'erro') return
  const { codigo } = f.erro
  if (codigo === 'dados_nao_carregados' || codigo === 'parametros_ausentes') {
    await atualizarSituacao()
    await roteador.replace(codigo === 'dados_nao_carregados' ? '/arquivos' : '/parametros')
  } else if (codigo === 'ia_nao_configurada' || codigo === 'dados_proprios_bloqueados') {
    await atualizarSituacao()
  }
})

// ---- decidir: uma por vez
const decidindo = ref(false)
const falhaDaDecisao = ref<{ id: number; texto: string } | null>(null)

async function decidir(rascunho: Rascunho, status: 'aprovado' | 'descartado') {
  if (decidindo.value) return
  decidindo.value = true
  falhaDaDecisao.value = null
  anuncio.value = ''
  try {
    const novo = await decidirRascunho(rascunho.id, status)
    // As seções de antes só têm um status cada, como a API devolve ao recarregar.
    const trocar = (lista: Rascunho[]) => lista.map((r) => (r.id === novo.id ? novo : r))
    const sem = (lista: Rascunho[]) => lista.filter((r) => r.id !== novo.id)
    let saiu = false
    let foiParaAprovados = false
    const atual = dados.value?.rodada
    if (atual) {
      const eraPendente = atual.pendentes_anteriores.some((r) => r.id === novo.id)
      const eraAprovado = atual.aprovados_anteriores.some((r) => r.id === novo.id)
      saiu = (eraPendente && novo.status !== 'pendente') || (eraAprovado && novo.status !== 'aprovado')
      foiParaAprovados = eraPendente && novo.status === 'aprovado'
      let aprovados = atual.aprovados_anteriores
      if (foiParaAprovados) aprovados = [novo, ...aprovados] // o mais recente primeiro
      else if (eraAprovado) aprovados = saiu ? sem(aprovados) : trocar(aprovados)
      dados.value = {
        rodada: {
          ...atual,
          rascunhos: trocar(atual.rascunhos),
          pendentes_anteriores:
            eraPendente && saiu ? sem(atual.pendentes_anteriores) : trocar(atual.pendentes_anteriores),
          aprovados_anteriores: aprovados,
        },
      }
    }
    anuncio.value =
      `Pedido para ${novo.nome_fornecedor}: ${textoDaSituacaoDoRascunho(novo.status).toLowerCase()}.` +
      (foiParaAprovados ? ' Agora está em “Aprovados antes”.' : '')
    // O cartão saiu daqui e levou o foco junto: ele vai para o aviso.
    if (saiu) {
      await nextTick()
      textoDoAnuncio.value?.focus()
    }
  } catch (e) {
    falhaDaDecisao.value = { id: rascunho.id, texto: textoAoDecidir(comoErroApi(e), rascunho.status) }
  } finally {
    decidindo.value = false
  }
}

async function atualizarTela() {
  falhaDaDecisao.value = null
  await carregar()
}

const grupos = computed(() =>
  [
    { titulo: 'Pedidos por fornecedor', lista: rodada.value?.rascunhos ?? [] },
    {
      titulo: 'Pendentes de preparações anteriores',
      lista: rodada.value?.pendentes_anteriores ?? [],
    },
  ].filter((g) => g.lista.length),
)
const falhaDe = (r: Rascunho) =>
  falhaDaDecisao.value?.id === r.id ? falhaDaDecisao.value.texto : ''
</script>

<template>
  <div ref="pagina">
    <h1 tabindex="-1">Preparar pedidos</h1>
    <p>O que pedir a cada fornecedor? Prepare os rascunhos e aprove ou descarte cada um.</p>
    <p>Os rascunhos são feitos por um agente de IA. Nada é enviado a fornecedores, e as contas são do
      app, não da IA.</p>

    <DialogoSair
      v-if="perguntando"
      titulo="Sair durante a preparação?"
      texto="A preparação pode continuar no servidor, e o resultado aparece quando você voltar."
      sair="Sair da tela"
      @decidir="decidirSaida"
    />

    <div v-if="agente && !podeRodar" class="aviso">
      <p v-if="!agente.configurado">
        O agente não está disponível: nenhum serviço de IA foi configurado neste app.
      </p>
      <p v-else>O agente não está disponível: o envio de dados à IA não foi liberado neste app.</p>
      <p>As sugestões de compra continuam funcionando.</p>
      <RouterLink class="botao secundario" to="/compras">Ver as compras</RouterLink>
    </div>

    <EstadoConsulta v-if="!dados" :erro="erro" :carregando="carregando" @tentar="tentarDeNovo" />
    <template v-else>
      <div v-if="erro" class="aviso" role="alert">
        <p>Não foi possível atualizar: {{ erro.message }} Os pedidos abaixo são os de antes.</p>
        <button type="button" class="secundario" :disabled="carregando" @click="carregar">
          Tentar de novo
        </button>
      </div>

      <!-- Sempre no documento, para o leitor de tela anunciar a mudança. -->
      <div role="status">
        <p v-if="emAndamento" class="cartao">
          <strong>Preparando os pedidos...</strong> Pode levar alguns minutos.
        </p>
        <p v-else-if="anuncio" ref="textoDoAnuncio" tabindex="-1">{{ anuncio }}</p>
      </div>

      <div v-if="falha && !emAndamento" class="aviso" role="alert">
        <template v-if="falha.tipo === 'erro'">
          <p>{{ textoAoRodar(falha.erro) }}</p>
          <RouterLink
            v-if="falha.erro.codigo === 'parametros_fora_dos_limites'"
            class="botao secundario"
            to="/parametros"
          >
            Corrigir parâmetros
          </RouterLink>
          <button
            v-else-if="falha.erro.codigo === 'rodada_em_andamento'"
            type="button"
            class="secundario"
            @click="carregar"
          >
            Ver se terminou
          </button>
        </template>
        <template v-else>
          <p v-if="falha.conferida">
            A conexão caiu e ainda não há resultado novo. A preparação pode continuar no servidor.
          </p>
          <p v-else>
            A conexão caiu e não deu para saber se a preparação terminou. Confira antes de tentar de
            novo.
          </p>
          <button type="button" class="secundario" :disabled="conferindo" @click="conferir">
            Ver se terminou
          </button>
        </template>
      </div>

      <template v-if="podeRodar">
        <ConfirmarEnvio
          v-if="confirmando"
          :tem-pendentes="temPendentes"
          :enviando="emAndamento"
          @enviar="enviar"
          @cancelar="cancelar"
        />
        <!-- Sem saber se a anterior terminou, não há nova tentativa. -->
        <p v-else-if="!(falha?.tipo === 'conexao' && !falha.conferida)">
          <button
            ref="botaoPreparar"
            type="button"
            :class="{ secundario: temPendentes }"
            :disabled="emAndamento"
            @click="abrirConfirmacao"
          >
            {{ rodada?.status === 'incompleta' || falha ? 'Tentar de novo' : 'Preparar pedidos' }}
          </button>
        </p>
      </template>

      <template v-if="rodada">
        <section class="cartao" aria-labelledby="titulo-resultado">
          <h2 id="titulo-resultado" ref="tituloDoResultado" tabindex="-1">
            {{ rodada.status === 'concluida' ? 'Resultado' : 'A preparação não terminou' }}
          </h2>
          <p>Preparação de {{ formatarDataHora(rodada.iniciada_em) }}.</p>
          <p v-if="rodada.status !== 'concluida'">{{ rodada.explicacao }}</p>
          <template v-else>
            <p v-if="rodada.resumo"><span class="ia">Texto da IA</span></p>
            <p v-if="rodada.resumo" class="livre">{{ rodada.resumo }}</p>
            <template v-if="rodada.resumo_do_app?.length">
              <p><span class="ia">Calculado pelo app</span></p>
              <p v-for="frase in rodada.resumo_do_app" :key="frase" class="livre">{{ frase }}</p>
            </template>
            <p v-if="!rodada.rascunhos.length">O agente não criou nenhum pedido nesta preparação.</p>
          </template>
        </section>

        <template v-for="grupo in grupos" :key="grupo.titulo">
          <h2>{{ grupo.titulo }}</h2>
          <CartaoRascunho
            v-for="r in grupo.lista"
            :key="r.id"
            :rascunho="r"
            :ocupado="decidindo || emAndamento"
            :falha="falhaDe(r)"
            @decidir="decidir(r, $event)"
            @atualizar="atualizarTela"
          />
        </template>

        <details v-if="rodada.aprovados_anteriores.length" class="cartao">
          <summary>Aprovados antes</summary>
          <p>Pedidos aprovados em preparações anteriores, do mais recente para o mais antigo.</p>
          <CartaoRascunho
            v-for="r in rodada.aprovados_anteriores"
            :key="r.id"
            :rascunho="r"
            :ocupado="decidindo || emAndamento"
            :falha="falhaDe(r)"
            @decidir="decidir(r, $event)"
            @atualizar="atualizarTela"
          />
        </details>

        <DetalhesDaRodada :rodada="rodada" />
      </template>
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

.livre {
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}
</style>
