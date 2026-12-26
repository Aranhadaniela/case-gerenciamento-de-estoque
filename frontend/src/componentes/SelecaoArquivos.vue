<script setup lang="ts">
import { onMounted, onUnmounted, ref, useTemplateRef } from 'vue'
import { ARQUIVOS, type Campo, type Selecao } from '@/api/dados'
import ColunasDoArquivo from './ColunasDoArquivo.vue'

const props = defineProps<{
  selecao: Selecao
  avisos: string[]
  comErro: string[] // nomes dos arquivos com erro no último envio
  aReescolher: Campo | null
  ocupado: boolean
}>()

const emit = defineEmits<{
  adicionar: [arquivos: File[]]
  trocar: [campo: Campo, arquivo: File]
  remover: [campo: Campo]
}>()

const varios = useTemplateRef('varios')
const um = useTemplateRef('um')
const arrastando = ref(false)
let campoEmTroca: Campo | null = null

function lerEscolha(evento: Event): File[] {
  const entrada = evento.target as HTMLInputElement
  const arquivos = [...(entrada.files ?? [])]
  entrada.value = '' // permite escolher de novo o mesmo arquivo, já corrigido
  return arquivos
}

function aoEscolherVarios(evento: Event) {
  emit('adicionar', lerEscolha(evento))
}

function escolherUm(campo: Campo) {
  campoEmTroca = campo
  um.value?.click()
}

function aoEscolherUm(evento: Event) {
  const [arquivo] = lerEscolha(evento)
  if (arquivo && campoEmTroca) emit('trocar', campoEmTroca, arquivo)
}

function aoSoltar(evento: DragEvent) {
  arrastando.value = false
  if (!props.ocupado) emit('adicionar', [...(evento.dataTransfer?.files ?? [])])
}

// Um arquivo solto fora da área faria o navegador abri-lo e perder a seleção.
const ignorar = (evento: DragEvent) => evento.preventDefault()
onMounted(() => {
  window.addEventListener('dragover', ignorar)
  window.addEventListener('drop', ignorar)
})
onUnmounted(() => {
  window.removeEventListener('dragover', ignorar)
  window.removeEventListener('drop', ignorar)
})
</script>

<template>
  <div
    class="area"
    :class="{ arrastando }"
    @dragover.prevent="arrastando = true"
    @dragleave="arrastando = false"
    @drop.prevent="aoSoltar"
  >
    <p>Arraste os arquivos para cá ou</p>
    <button type="button" :disabled="ocupado" @click="varios?.click()">Escolher arquivos</button>
    <input ref="varios" type="file" accept=".csv" multiple hidden @change="aoEscolherVarios" />
    <input ref="um" type="file" accept=".csv" hidden @change="aoEscolherUm" />
  </div>

  <div role="status">
    <ul v-if="avisos.length" class="aviso">
      <li v-for="(aviso, i) in avisos" :key="i">{{ aviso }}</li>
    </ul>
  </div>

  <ul class="cartao lista">
    <li v-for="{ campo, nome } in ARQUIVOS" :key="campo">
      <span class="nome">{{ nome }}</span>
      <span class="estado">
        <strong v-if="selecao[campo] && comErro.includes(nome)">
          <span aria-hidden="true">⚠</span> Tinha erros
        </strong>
        <template v-else-if="selecao[campo]">
          <span aria-hidden="true">●</span> Selecionado
        </template>
        <strong v-else-if="aReescolher === campo">
          <span aria-hidden="true">⚠</span> Escolha de novo
        </strong>
        <template v-else><span aria-hidden="true">○</span> Falta enviar</template>
      </span>
      <span class="acoes">
        <button
          type="button"
          class="secundario"
          :disabled="ocupado"
          :aria-label="`${selecao[campo] ? 'Trocar' : 'Escolher'} ${nome}`"
          @click="escolherUm(campo)"
        >
          {{ selecao[campo] ? 'Trocar' : 'Escolher' }}
        </button>
        <button
          v-if="selecao[campo]"
          type="button"
          class="discreto"
          :disabled="ocupado"
          :aria-label="`Remover ${nome}`"
          @click="emit('remover', campo)"
        >
          Remover
        </button>
      </span>
      <ColunasDoArquivo :nome="nome" />
    </li>
  </ul>
</template>

<style scoped>
.area {
  padding: 1.5rem;
  border: 2px dashed var(--cor-link);
  border-radius: 12px;
  background: var(--cor-suave);
  text-align: center;
}

.area p {
  margin-top: 0;
}

.area.arrastando {
  border-style: solid;
  background: #fff;
}

.lista {
  padding-block: 0.25rem;
  list-style: none;
}

.lista li {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 1rem;
  padding: 0.75rem 0;
}

.lista li + li {
  border-top: 1px solid var(--cor-borda);
}

.nome {
  flex: 1 1 12rem;
  font-weight: 600;
  overflow-wrap: anywhere;
}

.estado {
  flex: 1 1 8rem;
}

.acoes {
  display: flex;
  gap: 0.5rem;
}
</style>
