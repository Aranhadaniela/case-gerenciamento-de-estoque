<script setup lang="ts">
import { formatarNumero } from '@/composables/formatos'
import type { ArquivoComErros } from '@/tipos/api'

defineProps<{ arquivos: ArquivoComErros[] }>()

const ROTULOS = { ok: 'Sem erros', com_erro: 'Com erros', nao_conferido: 'Não conferido' }
</script>

<template>
  <section aria-labelledby="titulo-erros">
    <div class="aviso" role="alert">
      <h2 id="titulo-erros">Os arquivos têm erros</h2>
      <p>Nada foi gravado. Corrija os arquivos indicados, escolha só eles de novo e reenvie.</p>
    </div>

    <div v-for="item in arquivos" :key="item.arquivo" class="cartao">
      <h3>{{ item.arquivo }}: {{ ROTULOS[item.situacao] }}</h3>

      <p v-if="item.situacao === 'nao_conferido'">
        Não foi possível conferir este arquivo por completo, porque ele depende de outro que não pôde
        ser lido.
      </p>

      <template v-else-if="item.situacao === 'com_erro'">
        <p>{{ formatarNumero(item.quantidade_erros) }} {{ item.quantidade_erros === 1 ? 'erro' : 'erros' }}</p>
        <div class="rolagem" tabindex="0" role="region" :aria-label="`Erros de ${item.arquivo}`">
          <table>
            <thead>
              <tr>
                <th scope="col">Linha</th>
                <th scope="col">Campo</th>
                <th scope="col">Motivo</th>
                <th scope="col">Como corrigir</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(erro, i) in item.erros" :key="i">
                <td>{{ erro.linha ?? 'arquivo todo' }}</td>
                <td>{{ erro.campo ?? '—' }}</td>
                <td>{{ erro.motivo }}</td>
                <td>{{ erro.como_corrigir }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-if="item.erros_omitidos">
          Ficaram fora da lista: {{ formatarNumero(item.erros_omitidos) }}.
        </p>
      </template>
    </div>
  </section>
</template>

<style scoped>
.rolagem {
  overflow-x: auto;
}

table {
  width: 100%;
  min-width: 30rem;
  border-collapse: collapse;
  font-size: 0.875rem;
}

th,
td {
  padding: 0.5rem;
  border-bottom: 1px solid var(--cor-borda);
  text-align: left;
  vertical-align: top;
}
</style>
