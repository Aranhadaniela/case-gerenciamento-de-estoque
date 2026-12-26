<!-- Os cenários, um por linha. Em espaço estreito, cada um vira um bloco. -->
<script setup lang="ts">
import { formatarReais } from '@/composables/formatos'
import { textoDoValor, type Linha } from '@/composables/textosDoSimulador'

defineProps<{ linhas: Linha[]; ocupado: boolean }>()
defineEmits<{ usar: [linha: Linha] }>()
</script>

<template>
  <div class="lista-tabela">
    <!-- Os papéis são repetidos porque o CSS em blocos tira o sentido de tabela em alguns leitores. -->
    <table role="table" aria-label="Cenários comparados">
      <thead role="rowgroup">
        <tr role="row">
          <th role="columnheader" scope="col">Nível de serviço</th>
          <th role="columnheader" scope="col" class="numero">Capital no estoque de segurança</th>
          <th role="columnheader" scope="col" class="numero">Custo por ano</th>
          <th role="columnheader" scope="col" class="numero">Margem perdida por ano (o que se deixaria de ganhar com as vendas perdidas)</th>
          <th role="columnheader" scope="col" class="numero">Ganho estimado por ano</th>
          <th role="columnheader" scope="col">Aplicar</th>
        </tr>
      </thead>
      <tbody role="rowgroup">
        <tr v-for="linha in linhas" :key="linha.cenario.id" role="row">
          <td role="cell" class="produto">
            <span class="descricao">{{ linha.nome }}</span>
            <span v-if="linha.emUso" class="marca">Em uso</span>
            <span v-if="linha.recomendado" class="marca">Recomendado</span>
          </td>
          <td role="cell" data-rotulo="Capital no estoque de segurança" class="numero">
            {{ formatarReais(linha.cenario.total.capital) }}
          </td>
          <td role="cell" data-rotulo="Custo por ano" class="numero">
            {{ formatarReais(linha.cenario.total.custo_anual) }}
          </td>
          <td role="cell" data-rotulo="Margem perdida por ano (o que se deixaria de ganhar com as vendas perdidas)" class="numero">
            {{ formatarReais(linha.cenario.total.margem_perdida_ano) }}
          </td>
          <td role="cell" data-rotulo="Ganho estimado por ano" class="numero">
            {{ linha.base ? 'Base da comparação' : textoDoValor(linha.cenario.total.ganho_liquido) }}
          </td>
          <td role="cell">
            <!-- O recomendado tem o botão principal, no destaque acima. -->
            <button
              v-if="!linha.emUso && !linha.recomendado"
              type="button"
              class="secundario"
              :disabled="ocupado"
              :aria-label="`Usar este nível: ${linha.nome}`"
              @click="$emit('usar', linha)"
            >
              Usar este nível
            </button>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.marca {
  width: fit-content;
  white-space: nowrap;
  margin-top: 0.2rem;
  padding: 0 0.5rem;
  border-radius: 999px;
  background: var(--cor-suave);
  font-size: 0.8125rem;
  font-weight: 600;
}

/* O mesmo tamanho dos outros botões do app. */
button {
  font-size: 1rem;
  white-space: nowrap;
}
</style>
