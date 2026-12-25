<!-- Antes de cada rodada: o que vai para a IA e a confirmação, que não fica guardada. -->
<script setup lang="ts">
import { onMounted, ref, useTemplateRef } from 'vue'

defineProps<{ temPendentes: boolean; enviando: boolean }>()
const emit = defineEmits<{ enviar: []; cancelar: [] }>()

const confirmado = ref(false)
const titulo = useTemplateRef('titulo')
onMounted(() => titulo.value?.focus())
</script>

<template>
  <section
    class="cartao"
    aria-labelledby="titulo-envio"
    @keydown.esc="enviando || emit('cancelar')"
  >
    <h2 id="titulo-envio" ref="titulo" tabindex="-1">Antes de enviar</h2>
    <p>
      <strong>Vão para o serviço de IA:</strong> os códigos de produto e de fornecedor (como estão
      nos seus arquivos), classes, datas, quantidades e valores, como compras sugeridas, vendas
      médias, prazos, estoque, orçamento, margens e custos, além dos avisos do próprio app.
    </p>
    <p>
      <strong>Não vão:</strong> os arquivos, marcas, descrições, categorias, nomes de fornecedores,
      nomes de campanhas, números de pedido nem as suas observações.
    </p>
    <p v-if="temPendentes">
      Há rascunhos para revisar. Uma preparação concluída substitui os pendentes e mantém os
      aprovados.
    </p>
    <p>
      Os aprovados ficam guardados, mas deixam de aparecer aqui depois de uma nova preparação: copie
      antes as mensagens que ainda vai usar.
    </p>

    <label class="caixa">
      <input v-model="confirmado" type="checkbox" :disabled="enviando" />
      Confirmo o envio desses dados ao serviço de IA.
    </label>

    <div class="botoes">
      <button type="button" :disabled="!confirmado || enviando" @click="emit('enviar')">
        Enviar e preparar
      </button>
      <button type="button" class="secundario" :disabled="enviando" @click="emit('cancelar')">
        Cancelar
      </button>
    </div>
  </section>
</template>

<style scoped>
h2 {
  margin-top: 0;
}

.caixa {
  display: flex;
  align-items: flex-start;
  gap: 0.5rem;
}

.caixa input {
  width: 1.1rem;
  height: 1.1rem;
  margin: 0.2rem 0 0;
  flex: none;
}
</style>
