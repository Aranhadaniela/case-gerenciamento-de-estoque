<script setup lang="ts">
import { formatarDataHora, formatarNumero } from '@/composables/formatos'
import ColunasDoArquivo from './ColunasDoArquivo.vue'
import type { Situacao } from '@/tipos/api'

defineProps<{ situacao: Situacao }>()
</script>

<template>
  <section class="cartao">
    <template v-if="situacao.ultima_carga">
      <p>Última carga: <strong>{{ formatarDataHora(situacao.ultima_carga.carregada_em) }}</strong></p>
      <ul aria-label="Arquivos enviados">
        <li v-for="item in situacao.ultima_carga.arquivos" :key="item.arquivo">
          <span class="nome">{{ item.arquivo }}</span>
          <span>
            <span aria-hidden="true">✓</span> Enviado ·
            {{ formatarNumero(item.linhas_gravadas) }}
            {{ item.linhas_gravadas === 1 ? 'linha' : 'linhas' }}
          </span>
          <ColunasDoArquivo :nome="item.arquivo" />
        </li>
      </ul>
    </template>
    <p v-else>Não há registro da carga.</p>

    <p v-if="situacao.espaco.expira_em">
      Seus dados ficam guardados até <strong>{{ formatarDataHora(situacao.espaco.expira_em) }}</strong>.
      Usar o app adia essa data.
    </p>

    <details v-if="situacao.ultima_carga?.ajustes.length">
      <summary>Ajustes automáticos ({{ situacao.ultima_carga.ajustes.length }})</summary>
      <ul>
        <li v-for="ajuste in situacao.ultima_carga.ajustes" :key="ajuste.tipo">
          <strong>{{ formatarNumero(ajuste.quantidade) }}</strong>: {{ ajuste.explicacao }}
        </li>
      </ul>
    </details>
  </section>
</template>

<style scoped>
ul[aria-label] {
  margin: 0;
  padding: 0;
  list-style: none;
}

ul[aria-label] li {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 0.25rem 1rem;
  padding: 0.6rem 0;
  border-bottom: 1px solid var(--cor-borda);
}

.nome {
  flex: 1 1 12rem;
  font-weight: 600;
  overflow-wrap: anywhere;
}

summary {
  cursor: pointer;
  color: var(--cor-link);
}
</style>
