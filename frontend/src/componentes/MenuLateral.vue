<script setup lang="ts">
import { computed, ref, useTemplateRef, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { useSituacao } from '@/composables/useSituacao'
import { formatarData } from '@/composables/formatos'
import { origemDaFicha, telas } from '@/rotas'

const rota = useRoute()
const { situacao } = useSituacao()

const aberto = ref(false) // só importa em tela estreita
const botao = useTemplateRef('botao')
watch(
  () => rota.path,
  () => (aberto.value = false),
)

function fechar() {
  if (!aberto.value) return
  aberto.value = false
  botao.value?.focus()
}

// Tela fora do menu: fica marcado o item de onde ela foi aberta.
const marcado = computed(() => (rota.name === 'ficha' ? origemDaFicha(rota.query).caminho : null))
const liberado = computed(() => Boolean(situacao.value?.tem_dados && situacao.value.tem_parametros))
const grupos = (['Decidir', 'Configurar'] as const).map((nome) => ({
  nome,
  itens: telas.filter((tela) => tela.meta.grupo === nome),
}))
</script>

<template>
  <header class="menu" @keydown.esc="fechar">
    <div class="topo">
      <p class="nome">Decisão de estoque</p>
      <button
        ref="botao"
        type="button"
        class="abrir"
        aria-controls="navegacao"
        :aria-expanded="aberto"
        @click="aberto = !aberto"
      >
        {{ aberto ? 'Fechar menu' : 'Menu' }}
      </button>
    </div>

    <div id="navegacao" class="corpo" :class="{ aberto }">
      <nav aria-label="Principal">
        <div v-for="grupo in grupos" :key="grupo.nome">
          <h2 :id="`grupo-${grupo.nome}`">{{ grupo.nome }}</h2>
          <p v-if="grupo.nome === 'Decidir' && !liberado" id="motivo-bloqueio" class="nota">
            Disponível depois de enviar os dados e definir os parâmetros.
          </p>
          <ul :aria-labelledby="`grupo-${grupo.nome}`">
            <li v-for="tela in grupo.itens" :key="tela.path">
              <span
                v-if="grupo.nome === 'Decidir' && !liberado"
                class="item desabilitado"
                role="link"
                aria-disabled="true"
                aria-describedby="motivo-bloqueio"
              >
                {{ tela.meta.titulo }}
              </span>
              <RouterLink
                v-else
                class="item"
                :class="{ marcado: marcado === tela.path }"
                :aria-current="marcado === tela.path ? 'true' : undefined"
                :to="tela.path"
                @click="aberto = false"
              >
                {{ tela.meta.titulo }}
              </RouterLink>
            </li>
          </ul>
        </div>
      </nav>

      <p v-if="situacao?.data_referencia" class="nota rodape">
        Dados até {{ formatarData(situacao.data_referencia) }}
      </p>
    </div>
  </header>
</template>

<style scoped>
.menu {
  display: flex;
  flex-direction: column;
  padding: 1.25rem 0.75rem;
  background: var(--cor-menu);
  color: #fff;
  --cor-foco: var(--cor-destaque);
}

.topo {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
}

.nome {
  margin: 0;
  padding: 0 0.75rem;
  font-weight: 700;
}

.abrir {
  display: none;
  background: transparent;
  color: #fff;
  border-color: #fff;
}

.corpo {
  display: flex;
  flex: 1;
  flex-direction: column;
  justify-content: space-between;
}

h2 {
  margin: 1.5rem 0.75rem 0.5rem;
  font-size: 0.75rem;
  text-transform: uppercase;
  color: #bdbdbd;
}

ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

.item {
  display: block;
  padding: 0.5rem 0.75rem;
  border-radius: 8px;
  color: #fff;
  text-decoration: none;
}

a.item:hover {
  background: #333;
}

a.item.router-link-exact-active,
a.item.marcado {
  background: var(--cor-destaque);
  color: var(--cor-texto);
  font-weight: 600;
}

.desabilitado {
  color: #8a8a8a;
  cursor: not-allowed;
}

.nota {
  margin: 0 0.75rem 0.5rem;
  font-size: 0.75rem;
  color: #bdbdbd;
}

/* No computador o menu fica parado enquanto a página rola; em janela baixa, ele rola sozinho. */
@media not all and (max-width: 48rem) {
  .menu {
    position: sticky;
    top: 0;
    align-self: start;
    height: 100vh;
    overflow-y: auto;
  }
}

@media (max-width: 48rem) {
  .menu {
    padding: 0.75rem;
  }

  .abrir {
    display: inline-block;
  }

  .corpo {
    display: none;
  }

  .corpo.aberto {
    display: flex;
  }
}
</style>
