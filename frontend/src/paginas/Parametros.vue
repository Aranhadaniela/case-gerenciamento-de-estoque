<script setup lang="ts">
import { nextTick, onMounted, useTemplateRef } from 'vue'
import { RouterLink } from 'vue-router'
import AvisoErro from '@/componentes/AvisoErro.vue'
import CampoFormulario from '@/componentes/CampoFormulario.vue'
import DialogoSair from '@/componentes/DialogoSair.vue'
import {
  chaveCampanha,
  ERRO_DA_LISTA,
  MAX_CAMPANHAS,
  PRIMEIRA_DATA,
  REGRAS,
  ULTIMA_DATA,
  type Campo,
} from '@/composables/formularioParametros'
import PrimeirosPassos from '@/componentes/PrimeirosPassos.vue'
import { useParametros } from '@/composables/useParametros'
import { useSaidaSemSalvar } from '@/composables/useSaidaSemSalvar'
import { useSituacao } from '@/composables/useSituacao'

const {
  formulario,
  erroDeCarga,
  carregando,
  salvando,
  salvo,
  mudou,
  erroAoSalvar,
  errosNoTopo,
  erroDe,
  carregar,
  aoDigitar,
  aoSair,
  adicionarCampanha,
  removerCampanha,
  salvar,
} = useParametros()
const {
  situacao,
  erro: erroSituacao,
  carregando: consultando,
  atualizar,
} = useSituacao()
const { perguntando, decidir } = useSaidaSemSalvar(mudou)

onMounted(carregar)

const grupos: { titulo: string; explicacao?: string[]; campos: Campo[] }[] = [
  {
    titulo: 'Dinheiro',
    campos: [
      'orcamento_90_dias',
      'custo_capital_ano',
      'custo_armazenagem_mes',
      'desconto_maximo',
    ],
  },
  {
    titulo: 'Nível de serviço',
    explicacao: [
      'É a chance de não faltar produto até a próxima entrega. Maior significa menos falta e mais dinheiro preso em estoque.',
      'A: os que mais faturam, que somam até 80% da receita dos últimos 180 dias (quem cruza os 80% ainda é A). B: os seguintes, até 95%. C: os demais, inclusive sem venda.',
    ],
    campos: ['nivel_servico.A', 'nivel_servico.B', 'nivel_servico.C'],
  },
  { titulo: 'Estoque', campos: ['limite_cobertura_dias', 'periodo_revisao_dias'] },
]
const PARTES = ['nome', 'inicio', 'fim'] as const
type Parte = (typeof PARTES)[number]
const ROTULOS: Record<Parte, string> = { nome: 'Nome', inicio: 'Início', fim: 'Fim' }

/** O erro das datas pode estar em qualquer uma das duas. */
function aoDigitarNaCampanha(id: number, parte: Parte) {
  const afetadas: Parte[] = parte === 'nome' ? ['nome'] : ['inicio', 'fim']
  afetadas.forEach((p) => aoDigitar(chaveCampanha(id, p)))
}

const ajudaDe = (campo: Campo) => (REGRAS[campo] as { ajuda?: string }).ajuda

const pagina = useTemplateRef('pagina')
const resultado = useTemplateRef('resultado')
const falha = useTemplateRef('falha')
async function aoSalvar() {
  const desfecho = await salvar()
  await nextTick()
  if (desfecho === 'salvo') resultado.value?.focus()
  else if (desfecho === 'invalido') {
    pagina.value?.querySelector<HTMLElement>('[aria-invalid="true"], .erro-lista')?.focus()
  } else if (desfecho === 'falhou') falha.value?.focus()
}

async function aoAdicionar() {
  adicionarCampanha()
  await nextTick()
  pagina.value?.querySelector<HTMLElement>('.campanha:last-of-type input')?.focus()
}

async function aoRemover(id: number) {
  removerCampanha(id)
  await nextTick()
  // Ainda no limite, o botão de adicionar está desligado: o foco vai para o aviso.
  pagina.value?.querySelector<HTMLElement>('.adicionar:not(:disabled), .erro-lista, .limite')?.focus()
}
</script>

<template>
  <div ref="pagina">
    <h1>Parâmetros</h1>
    <p>Com quais regras o app deve calcular? Preencha e salve.</p>
    <PrimeirosPassos :atual="2" />

    <DialogoSair v-if="perguntando" @decidir="decidir" />

    <template v-if="!formulario">
      <AvisoErro
        v-if="erroDeCarga"
        :mensagem="erroDeCarga.message"
        :ocupado="carregando"
        @tentar="carregar"
      />
      <p v-else role="status">Carregando...</p>
    </template>

    <form v-else novalidate @submit.prevent="aoSalvar">
      <div v-if="errosNoTopo.length || erroAoSalvar" ref="falha" class="aviso" role="alert" tabindex="-1">
        <p v-if="erroAoSalvar">
          <strong>Erro:</strong>
          {{
            erroAoSalvar.status === 403
              ? 'O endereço usado não é aceito. Abra o app por http://localhost:5173.'
              : erroAoSalvar.message
          }}
        </p>
        <p v-for="(texto, i) in errosNoTopo" :key="i"><strong>Erro:</strong> {{ texto }}</p>
        <p>Nada foi salvo. O que você digitou continua aqui.</p>
      </div>

      <fieldset v-for="grupo in grupos" :key="grupo.titulo" class="cartao" :disabled="salvando">
        <legend>{{ grupo.titulo }}</legend>
        <p v-for="texto in grupo.explicacao" :key="texto" class="explicacao">{{ texto }}</p>
        <div class="grade">
          <CampoFormulario
            v-for="campo in grupo.campos"
            :key="campo"
            v-model="formulario.valores[campo]"
            numero
            :rotulo="REGRAS[campo].rotulo"
            :unidade="REGRAS[campo].unidade"
            :ajuda="ajudaDe(campo)"
            :erro="erroDe(campo)"
            @digitar="aoDigitar(campo)"
            @sair="aoSair(campo)"
          />
        </div>
      </fieldset>

      <fieldset class="cartao" :disabled="salvando">
        <legend>Campanhas</legend>
      <p class="explicacao">
        Promoções, contadas à parte da venda normal. Ex.: Black Friday, 23/11 a 30/11.
      </p>
        <p v-if="!formulario.campanhas.length" class="explicacao">Nenhuma campanha.</p>
        <p v-if="erroDe(ERRO_DA_LISTA)" class="aviso erro-lista" tabindex="-1">
          <strong>Erro:</strong> {{ erroDe(ERRO_DA_LISTA) }}
        </p>
        <fieldset v-for="(campanha, i) in formulario.campanhas" :key="campanha.id" class="campanha">
          <legend>Campanha {{ i + 1 }}</legend>
          <div class="grade">
            <CampoFormulario
              v-for="parte in PARTES"
              :key="parte"
              v-model="campanha[parte]"
              :tipo="parte === 'nome' ? 'text' : 'date'"
              :rotulo="ROTULOS[parte]"
              :erro="erroDe(chaveCampanha(campanha.id, parte))"
              :min="parte === 'nome' ? undefined : PRIMEIRA_DATA"
              :max="parte === 'nome' ? undefined : ULTIMA_DATA"
              @digitar="aoDigitarNaCampanha(campanha.id, parte)"
              @sair="aoSair(chaveCampanha(campanha.id, parte))"
            />
          </div>
          <button
            type="button"
            class="discreto"
            :aria-label="`Remover campanha ${i + 1}`"
            @click="aoRemover(campanha.id)"
          >
            Remover
          </button>
        </fieldset>
        <button
          type="button"
          class="secundario adicionar"
          :disabled="formulario.campanhas.length >= MAX_CAMPANHAS"
          @click="aoAdicionar"
        >
          Adicionar campanha
        </button>
        <p
          v-if="formulario.campanhas.length === MAX_CAMPANHAS"
          class="explicacao limite"
          tabindex="-1"
        >
          Limite de {{ MAX_CAMPANHAS }} campanhas. Remova uma para adicionar outra.
        </p>
      </fieldset>

      <p v-if="mudou" class="pendente">Há mudanças não salvas.</p>
      <div class="botoes">
        <button type="submit" :disabled="salvando">
          {{ salvando ? 'Salvando...' : 'Salvar parâmetros' }}
        </button>
      </div>

      <div ref="resultado" tabindex="-1">
        <div role="status">
          <p v-if="salvo"><strong>Parâmetros salvos.</strong></p>
        </div>
        <template v-if="salvo">
          <div v-if="situacao" class="botoes">
            <RouterLink v-if="situacao.tem_dados" class="botao" to="/">Ver a visão geral</RouterLink>
            <RouterLink v-else class="botao" to="/arquivos">Enviar arquivos</RouterLink>
          </div>
          <AvisoErro
            v-else-if="erroSituacao"
            :mensagem="erroSituacao.message"
            :ocupado="consultando"
            @tentar="atualizar"
          />
        </template>
      </div>
    </form>
  </div>
</template>

<style scoped>
fieldset {
  min-width: 0;
}

legend {
  padding: 0 0.25rem;
  font-weight: 600;
}

.explicacao {
  margin-top: 0;
}

.grade {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(15rem, 100%), 1fr));
  align-items: start;
  gap: 1rem;
}

.campanha {
  margin: 0 0 1rem;
  padding: 0.75rem;
  border: 1px solid var(--cor-borda);
  border-radius: 8px;
}

.pendente {
  margin-bottom: 0;
  font-size: 0.875rem;
  color: var(--cor-aviso-texto);
}
</style>
