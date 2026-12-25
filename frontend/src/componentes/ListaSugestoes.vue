<!-- As sugestões de um grupo, 50 por vez. Em espaço estreito, cada uma vira um bloco. -->
<script setup lang="ts">
import { computed, nextTick, useTemplateRef } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { formatarData, formatarReais } from '@/composables/formatos'
import { textoDaQuantidade, textoDoAlerta, textoDoMotivo } from '@/composables/textosDeCompras'
import type { Sugestao } from '@/tipos/api'

const POR_VEZ = 50

const props = defineProps<{ sugestoes: Sugestao[]; rotulo: string }>()
// Quem usa guarda quantas estão à mostra: trocar de aba não esquece.
const limite = defineModel<number>('limite', { required: true })

const rota = useRoute()
const visiveis = computed(() => props.sugestoes.slice(0, limite.value))
const corpo = useTemplateRef('corpo')

async function mostrarMais() {
  const primeiraNova = limite.value
  limite.value += POR_VEZ
  await nextTick()
  corpo.value?.querySelectorAll<HTMLElement>('tr')[primeiraNova]?.focus()
}
</script>

<template>
  <div class="lista">
    <!-- Os papéis são repetidos porque o CSS em blocos tira o sentido de tabela em alguns leitores. -->
    <table role="table" :aria-label="rotulo">
      <thead role="rowgroup">
        <tr role="row">
          <th role="columnheader" scope="col">Produto</th>
          <th role="columnheader" scope="col">Pedir até</th>
          <th role="columnheader" scope="col">Chegada prevista</th>
          <th role="columnheader" scope="col" class="numero">Quantidade</th>
          <th role="columnheader" scope="col" class="numero">Valor</th>
        </tr>
      </thead>
      <tbody ref="corpo" role="rowgroup">
        <!-- O mesmo SKU pode se repetir: a posição entra na chave. -->
        <tr v-for="(s, i) in visiveis" :key="`${s.sku}|${s.data_limite}|${i}`" role="row" tabindex="-1">
          <td role="cell" class="produto">
            <!-- A consulta (aba e linhas) vai junto, para a ficha saber para onde voltar. -->
            <RouterLink
              class="descricao"
              :to="{ name: 'ficha', params: { sku: s.sku }, query: rota.query }"
            >
              {{ s.descricao }}
            </RouterLink>
            <span class="codigo">{{ s.sku }} · Fornecedor {{ s.fornecedor }}</span>
            <span v-if="s.motivo_orcamento" class="motivo">
              Ficou fora: {{ textoDoMotivo(s.motivo_orcamento) }}
            </span>
            <span v-for="alerta in s.alertas" :key="alerta" class="alerta">
              {{ textoDoAlerta(alerta, s.data_estoque_acaba) }}
            </span>
          </td>
          <td role="cell" data-rotulo="Pedir até">{{ formatarData(s.data_limite) }}</td>
          <td role="cell" data-rotulo="Chegada prevista">{{ formatarData(s.chegada_prevista) }}</td>
          <td role="cell" data-rotulo="Quantidade" class="numero">
            {{ textoDaQuantidade(s.quantidade_unidades, s.caixas) }}
          </td>
          <td role="cell" data-rotulo="Valor" class="numero">{{ formatarReais(s.valor) }}</td>
        </tr>
      </tbody>
    </table>
    <button v-if="sugestoes.length > limite" type="button" class="secundario mais" @click="mostrarMais">
      Mostrar mais
    </button>
  </div>
</template>

<style scoped>
.lista {
  container-type: inline-size;
}

table {
  width: 100%;
  border-collapse: collapse;
  background: var(--cor-cartao);
  font-size: 0.875rem;
}

th,
td {
  padding: 0.6rem 0.75rem;
  border-bottom: 1px solid var(--cor-borda);
  text-align: left;
  vertical-align: top;
}

.numero {
  text-align: right;
}

.produto {
  overflow-wrap: anywhere;
}

.produto span,
.produto a {
  display: block;
}

.descricao {
  font-weight: 600;
}

.alerta,
.motivo {
  margin-top: 0.2rem;
  color: var(--cor-aviso-texto);
}

.mais {
  margin-top: 1rem;
}

@container (max-width: 40rem) {
  /* Some da vista, mas continua para o leitor de tela. */
  thead {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }

  table,
  tbody,
  tr,
  td {
    display: block;
  }

  table {
    background: none;
  }

  tr {
    margin-bottom: 0.75rem;
    padding: 0.5rem 0.75rem;
    border: 1px solid var(--cor-borda);
    border-radius: 12px;
    background: var(--cor-cartao);
  }

  td {
    padding: 0.2rem 0;
    border: 0;
  }

  td[data-rotulo] {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0 0.75rem;
  }

  td[data-rotulo]::before {
    content: attr(data-rotulo);
    font-weight: 500;
  }
}
</style>
