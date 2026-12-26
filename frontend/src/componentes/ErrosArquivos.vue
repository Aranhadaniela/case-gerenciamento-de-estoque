<script setup lang="ts">
import { agruparErros, type GrupoDeErros } from '@/composables/agruparErros'
import { formatarNumero } from '@/composables/formatos'
import type { ArquivoComErros } from '@/tipos/api'

defineProps<{ arquivos: ArquivoComErros[] }>()

const ROTULOS = { ok: 'Sem erros', com_erro: 'Com erros', nao_conferido: 'Não conferido' }
const EXEMPLOS = 5

const linhas = (lista: GrupoDeErros['linhas']) => lista.map((l) => l ?? 'arquivo todo').join(', ')

/** Com erros fora da lista, o total de um grupo não é o do arquivo: a tela diz. */
function quantidade(grupo: GrupoDeErros, arquivo: ArquivoComErros) {
  const n = grupo.linhas.length
  const texto = `${formatarNumero(n)} ${n === 1 ? 'erro' : 'erros'}`
  return arquivo.erros_omitidos ? `${texto} entre os listados` : texto
}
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
        <p v-if="item.erros_omitidos">
          Só {{ formatarNumero(item.erros.length) }} estão listados. As quantidades abaixo contam
          apenas esses. Ficaram fora da lista: {{ formatarNumero(item.erros_omitidos) }}.
        </p>
        <ul class="grupos" :aria-label="`Erros de ${item.arquivo}`">
          <li v-for="(grupo, i) in agruparErros(item.erros)" :key="i">
            <p><strong>{{ grupo.motivo }}</strong> · {{ quantidade(grupo, item) }}</p>
            <p>Como corrigir: {{ grupo.como_corrigir }}</p>
            <p>
              {{ grupo.linhas.length === 1 ? 'Linha' : 'Linhas' }}:
              {{ linhas(grupo.linhas.slice(0, EXEMPLOS)) }}{{ grupo.linhas.length > EXEMPLOS ? '…' : '' }}
            </p>
            <details v-if="grupo.linhas.length > EXEMPLOS">
              <summary>
                {{ item.erros_omitidos ? 'Ver todas as linhas listadas' : 'Ver todas as linhas' }}
              </summary>
              <p>{{ linhas(grupo.linhas) }}</p>
            </details>
          </li>
        </ul>
      </template>
    </div>
  </section>
</template>

<style scoped>
.grupos {
  margin: 0;
  padding: 0;
  list-style: none;
  font-size: 0.875rem;
  overflow-wrap: anywhere;
}

.grupos li {
  padding: 0.5rem 0;
  border-top: 1px solid var(--cor-borda);
}

.grupos p {
  margin: 0;
}

summary {
  width: fit-content;
  cursor: pointer;
  color: var(--cor-link);
}
</style>
