<script setup lang="ts">
import { formatarData, formatarReais } from '@/composables/formatos'
import {
  GRUPOS,
  textoDaQuantidade,
  textoDoAlerta,
  textoDoMotivo,
} from '@/composables/textosDeCompras'
import type { DetalheSku } from '@/tipos/api'

defineProps<{ sugestoes: DetalheSku['sugestoes_compra']; descontinuado: boolean }>()

const nomeDoGrupo = (id: string) => GRUPOS.find((g) => g.id === id)?.nome ?? 'Outro grupo'
</script>

<template>
  <section aria-labelledby="titulo-sugestoes">
    <h2 id="titulo-sugestoes">Sugestões de compra</h2>
    <p v-if="!sugestoes.length" class="cartao">
      Nenhuma sugestão de compra para este produto.
      <template v-if="descontinuado">Produto descontinuado não recebe sugestão.</template>
    </p>
    <ul v-else aria-label="Sugestões de compra">
      <li v-for="(s, i) in sugestoes" :key="`${s.data_limite}|${i}`" class="cartao">
        <dl class="dados">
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
          <div>
            <dt>Grupo</dt>
            <dd>{{ nomeDoGrupo(s.grupo) }}</dd>
          </div>
        </dl>
        <p v-if="s.motivo_orcamento" class="alerta">
          Ficou fora: {{ textoDoMotivo(s.motivo_orcamento) }}
        </p>
        <p v-for="alerta in s.alertas" :key="alerta" class="alerta">
          {{ textoDoAlerta(alerta, s.data_estoque_acaba) }}
        </p>
      </li>
    </ul>
  </section>
</template>

<style scoped>
ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

.alerta {
  margin: 0.5rem 0 0;
  font-size: 0.875rem;
  color: var(--cor-aviso-texto);
}
</style>
