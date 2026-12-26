<script setup lang="ts">
import { computed, nextTick, ref, useTemplateRef, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import ApagarDados from '@/componentes/ApagarDados.vue'
import AvisoErro from '@/componentes/AvisoErro.vue'
import ErrosArquivos from '@/componentes/ErrosArquivos.vue'
import InicioDoApp from '@/componentes/InicioDoApp.vue'
import PrimeirosPassos from '@/componentes/PrimeirosPassos.vue'
import ResumoCarga from '@/componentes/ResumoCarga.vue'
import SelecaoArquivos from '@/componentes/SelecaoArquivos.vue'
import { ARQUIVOS, ENDERECO_DOS_EXEMPLOS } from '@/api/dados'
import { useDemonstracao } from '@/composables/useDemonstracao'
import { mensagemDoEnvio, useEnvio } from '@/composables/useEnvio'
import { useSituacao } from '@/composables/useSituacao'

const { situacao, erro: erroSituacao, carregando, atualizar } = useSituacao()
const {
  selecao,
  avisos,
  aReescolher,
  enviando,
  erro,
  relatorio,
  substituindo,
  completo,
  adicionar,
  trocar,
  remover,
  limpar,
  enviar,
} = useEnvio()
const { explorando, erro: erroDemonstracao, explorar } = useDemonstracao()
const rota = useRoute()
const roteador = useRouter()

// Vindo de "Importar meus dados" na faixa da demonstração: abre direto a escolha dos arquivos.
watch(
  () => rota.query.importar,
  (importar) => {
    if (!importar || rota.path !== '/arquivos') return
    substituindo.value = true
    void roteador.replace('/arquivos')
  },
  { immediate: true },
)

const escolhendo = computed(() => !situacao.value?.tem_dados || substituindo.value)
const titulo = computed(() => {
  if (!situacao.value) return 'Arquivos'
  if (!situacao.value.tem_dados) return 'Comece por aqui'
  if (!substituindo.value) return 'Arquivos'
  return situacao.value.demonstracao ? 'Importar meus dados' : 'Substituir arquivos'
})
const escolhidos = computed(() => ARQUIVOS.filter(({ campo }) => selecao.value[campo]).length)
const faltam = computed(() => {
  const n = ARQUIVOS.length - escolhidos.value
  return n === 1 ? 'Falta 1 arquivo para enviar.' : `Faltam ${n} arquivos para enviar.`
})
const comErro = computed(
  () => relatorio.value?.filter((a) => a.situacao === 'com_erro').map((a) => a.arquivo) ?? [],
)

const anuncio = ref('') // lido por leitor de tela
const cabecalho = useTemplateRef('cabecalho')

async function concluir(mensagem: string) {
  anuncio.value = mensagem
  await nextTick()
  cabecalho.value?.focus()
}

async function aoEnviar() {
  anuncio.value = ''
  if (await enviar()) await concluir('Arquivos aceitos. Os dados foram gravados.')
}

async function aoExplorar() {
  anuncio.value = ''
  if (!(await explorar())) return
  limpar()
  // Quem saiu da tela enquanto carregava não é puxado de volta.
  if (rota.path === '/arquivos') await roteador.push('/')
}

const importar = useTemplateRef('importar')

function irParaImportar() {
  importar.value?.focus()
  importar.value?.scrollIntoView()
}

async function aoApagar() {
  limpar()
  // Atualizar aqui: isso tira o componente ApagarDados da tela, e depois disso ele não avisa mais.
  await atualizar()
  await concluir('Seus dados foram apagados.')
}

function substituir() {
  anuncio.value = ''
  substituindo.value = true
}
</script>

<template>
  <h1 ref="cabecalho" tabindex="-1">{{ titulo }}</h1>
  <template v-if="situacao && !situacao.tem_dados">
    <InicioDoApp
      :explorando="explorando"
      :ocupado="explorando || enviando"
      @explorar="aoExplorar"
      @importar="irParaImportar"
    />
    <p v-if="erroDemonstracao" class="aviso" role="alert">
      <strong>Erro:</strong> {{ mensagemDoEnvio(erroDemonstracao) }}
    </p>
    <h2 ref="importar" tabindex="-1">Importar meus dados</h2>
  </template>
  <p v-if="situacao">
    {{
      escolhendo
        ? 'Quais dados o app vai usar? Escolha os 5 arquivos e envie.'
        : 'Quais dados o app está usando? Confira e substitua se mudaram.'
    }}
  </p>
  <PrimeirosPassos :atual="1" />
  <p role="status">{{ anuncio }}</p>

  <template v-if="!situacao">
    <AvisoErro
      v-if="erroSituacao"
      :mensagem="erroSituacao.message"
      :ocupado="carregando"
      @tentar="atualizar"
    />
    <p v-else role="status">Carregando...</p>
  </template>

  <template v-else-if="escolhendo">
    <div class="progresso">
      <label for="progresso-arquivos" aria-live="polite">
        {{ escolhidos }} de {{ ARQUIVOS.length }} arquivos escolhidos
      </label>
      <progress id="progresso-arquivos" :max="ARQUIVOS.length" :value="escolhidos" />
    </div>

    <p v-if="!situacao.tem_dados && situacao.espaco.expirado" class="aviso">
      Seus dados anteriores venceram. Envie os arquivos de novo.
    </p>
    <p v-if="situacao.tem_dados" class="aviso">
      Os dados atuais só serão trocados se os cinco arquivos forem aceitos. Os parâmetros e as
      decisões continuam.
      <template v-if="situacao.demonstracao">
        Os parâmetros são os de exemplo: confira depois de enviar.
      </template>
    </p>

    <p>
      <a :href="ENDERECO_DOS_EXEMPLOS" download>Baixar arquivos de exemplo</a>: um zip com dados
      fictícios, que serve de modelo.
    </p>

    <ErrosArquivos v-if="relatorio" :arquivos="relatorio" />

    <SelecaoArquivos
      :selecao="selecao"
      :avisos="avisos"
      :com-erro="comErro"
      :a-reescolher="aReescolher"
      :ocupado="enviando"
      @adicionar="adicionar"
      @trocar="trocar"
      @remover="remover"
    />

    <p v-if="erro" class="aviso" role="alert"><strong>Erro:</strong> {{ mensagemDoEnvio(erro) }}</p>

    <div role="status">
      <p v-if="enviando">Conferindo os arquivos... Isso pode levar alguns segundos.</p>
    </div>

    <div class="botoes">
      <button
        type="button"
        :disabled="!completo || enviando || explorando"
        :aria-describedby="completo ? undefined : 'faltam-arquivos'"
        @click="aoEnviar"
      >
        Enviar arquivos
      </button>
      <button v-if="substituindo" type="button" class="secundario" :disabled="enviando" @click="limpar">
        Cancelar
      </button>
    </div>
    <p v-if="!completo" id="faltam-arquivos">{{ faltam }}</p>
  </template>

  <template v-else>
    <ResumoCarga :situacao="situacao" />
    <div class="botoes">
      <RouterLink v-if="situacao.tem_parametros" class="botao" to="/">Ver a visão geral</RouterLink>
      <RouterLink v-else class="botao" to="/parametros">Definir parâmetros</RouterLink>
      <button type="button" class="secundario" @click="substituir">Substituir arquivos</button>
    </div>
    <ApagarDados @apagado="aoApagar" />
  </template>
</template>

<style scoped>
.progresso {
  margin-bottom: 1rem;
}

.progresso label {
  display: block;
  font-weight: 600;
}

/* A borda e o texto acima dizem o mesmo sem depender da cor. */
progress {
  width: 100%;
  height: 1rem;
  appearance: none;
  overflow: hidden;
  border: 2px solid var(--cor-texto);
  border-radius: 999px;
  background: var(--cor-cartao);
}

progress::-webkit-progress-bar {
  background: var(--cor-cartao);
}

progress::-webkit-progress-value {
  background: var(--cor-link);
}

progress::-moz-progress-bar {
  background: var(--cor-link);
}
</style>
