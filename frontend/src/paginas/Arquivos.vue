<script setup lang="ts">
import { computed, nextTick, ref, useTemplateRef } from 'vue'
import { RouterLink } from 'vue-router'
import ApagarDados from '@/componentes/ApagarDados.vue'
import AvisoErro from '@/componentes/AvisoErro.vue'
import ErrosArquivos from '@/componentes/ErrosArquivos.vue'
import ResumoCarga from '@/componentes/ResumoCarga.vue'
import SelecaoArquivos from '@/componentes/SelecaoArquivos.vue'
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

const escolhendo = computed(() => !situacao.value?.tem_dados || substituindo.value)
const titulo = computed(() => {
  if (!situacao.value) return 'Arquivos'
  if (!situacao.value.tem_dados) return 'Suba os arquivos para começar'
  return substituindo.value ? 'Substituir arquivos' : 'Arquivos'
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
    <p v-if="!situacao.tem_dados && situacao.espaco.expirado" class="aviso">
      Seus dados anteriores venceram. Envie os arquivos de novo.
    </p>
    <p v-if="situacao.tem_dados" class="aviso">
      Os dados atuais só serão trocados se os cinco arquivos forem aceitos. Os parâmetros e as
      decisões continuam.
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
      <button type="button" :disabled="!completo || enviando" @click="aoEnviar">Enviar arquivos</button>
      <button v-if="substituindo" type="button" class="secundario" :disabled="enviando" @click="limpar">
        Cancelar
      </button>
    </div>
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
