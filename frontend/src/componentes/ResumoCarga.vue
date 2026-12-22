<script setup lang="ts">
import { formatarDataHora, formatarNumero } from '@/composables/formatos'
import type { Situacao } from '@/tipos/api'

defineProps<{ situacao: Situacao }>()
</script>

<template>
  <section class="cartao">
    <template v-if="situacao.ultima_carga">
      <p>Última carga: <strong>{{ formatarDataHora(situacao.ultima_carga.carregada_em) }}</strong></p>
      <table>
        <thead>
          <tr>
            <th scope="col">Arquivo</th>
            <th scope="col" class="numero">Linhas gravadas</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in situacao.ultima_carga.arquivos" :key="item.arquivo">
            <td>{{ item.arquivo }}</td>
            <td class="numero">{{ formatarNumero(item.linhas_gravadas) }}</td>
          </tr>
        </tbody>
      </table>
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
table {
  width: 100%;
  border-collapse: collapse;
}

th,
td {
  padding: 0.4rem 0;
  border-bottom: 1px solid var(--cor-borda);
  text-align: left;
  overflow-wrap: anywhere;
}

.numero {
  text-align: right;
}

@media (max-width: 48rem) {
  table {
    font-size: 0.875rem;
  }
}

summary {
  cursor: pointer;
  color: var(--cor-link);
}
</style>
