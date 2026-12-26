<!-- Fora do orçamento: um bloco por produto, com as compras dele embaixo, 20 produtos por vez. -->
<script setup lang="ts">
import { computed, nextTick, useTemplateRef } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { formatarData, formatarReais } from '@/composables/formatos'
import {
  textoDaQuantidade,
  textoDoAlerta,
  textoDoMotivo,
  type Produto,
} from '@/composables/textosDeCompras'
import { POR_VEZ } from '@/composables/useAbaNoEndereco'

const props = defineProps<{ produtos: Produto[] }>()
const limite = defineModel<number>('limite', { required: true })

const rota = useRoute()
const visiveis = computed(() => props.produtos.slice(0, limite.value))
const temDependente = computed(() =>
  props.produtos.some((p) =>
    p.sugestoes.some((s) => s.motivo_orcamento === 'depende_da_compra_anterior'),
  ),
)
const lista = useTemplateRef('lista')

async function mostrarMais() {
  const primeiroNovo = limite.value
  limite.value += POR_VEZ.fora_do_orcamento
  await nextTick()
  lista.value?.querySelectorAll<HTMLElement>('h2')[primeiroNovo]?.focus()
}
</script>

<template>
  <p v-if="temDependente" class="explicacao">
    "Depende da compra anterior": a compra anterior do mesmo produto ficou fora, então esta também
    fica.
  </p>
  <div ref="lista">
    <section v-for="p in visiveis" :key="p.sku" class="cartao produto">
      <h2 tabindex="-1">
        <RouterLink :to="{ name: 'ficha', params: { sku: p.sku }, query: rota.query }">
          {{ p.descricao }}
        </RouterLink>
      </h2>
      <p class="codigo">{{ p.sku }} · Fornecedor {{ p.fornecedor }}</p>
      <ul :aria-label="`Compras de ${p.descricao}`">
        <li v-for="(s, i) in p.sugestoes" :key="`${s.data_limite}|${i}`">
          <dl>
            <div>
              <dt>Pedir até</dt>
              <dd>{{ formatarData(s.data_limite) }}</dd>
            </div>
            <div>
              <dt>Chegada prevista</dt>
              <dd>{{ formatarData(s.chegada_prevista) }}</dd>
            </div>
            <div>
              <dt>Quantidade</dt>
              <dd>{{ textoDaQuantidade(s.quantidade_unidades, s.caixas) }}</dd>
            </div>
            <div>
              <dt>Valor</dt>
              <dd>{{ formatarReais(s.valor) }}</dd>
            </div>
            <div v-if="s.motivo_orcamento">
              <dt>Motivo</dt>
              <dd class="motivo">{{ textoDoMotivo(s.motivo_orcamento) }}</dd>
            </div>
          </dl>
          <span v-if="s.ja_aprovada" class="ja-aprovada">Já aprovada</span>
          <!-- Um alerta com o mesmo código do motivo diria a mesma frase duas vezes. -->
          <p
            v-for="alerta in s.alertas.filter((a) => a !== s.motivo_orcamento)"
            :key="alerta"
            class="alerta"
          >
            {{ textoDoAlerta(alerta, s.data_estoque_acaba) }}
          </p>
        </li>
      </ul>
    </section>
  </div>
  <button v-if="produtos.length > limite" type="button" class="secundario" @click="mostrarMais">
    Mostrar mais
  </button>
</template>

<style scoped>
.explicacao {
  font-size: 0.875rem;
}

.produto {
  container-type: inline-size;
  overflow-wrap: anywhere;
}

h2 {
  margin: 0;
  font-size: 1rem;
}

.codigo {
  margin: 0;
  font-size: 0.875rem;
}

ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  padding-top: 0.5rem;
  margin-top: 0.5rem;
  border-top: 1px solid var(--cor-borda);
  font-size: 0.875rem;
}

dl {
  display: grid;
  grid-template-columns: 1fr 1fr 1.2fr 1fr 1.6fr;
  gap: 0.25rem 1rem;
  margin: 0;
}

dt {
  font-size: 0.75rem;
}

dd {
  margin: 0;
  font-weight: 600;
}

.motivo,
.alerta {
  color: var(--cor-aviso-texto);
}

.alerta {
  margin: 0.25rem 0 0;
}

/* Estreito: um campo por linha, com o nome de um lado e o valor do outro. */
@container (max-width: 40rem) {
  dl {
    grid-template-columns: 1fr;
  }

  dl div {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 0 0.75rem;
  }
}
</style>
