<!-- Estoque por dia. O resumo em texto, fora daqui, diz o essencial para quem não vê o desenho. -->
<script setup lang="ts">
import type { EChartsType } from 'echarts/core'
import { onMounted, onUnmounted, ref, useTemplateRef, watch } from 'vue'
import { formatarData, formatarNumero } from '@/composables/formatos'
import { serieDoGrafico, type Dia } from '@/composables/serieDoGrafico'

const props = defineProps<{ dias: Dia[] }>()

const area = useTemplateRef('area')
const falhou = ref(false)
let grafico: EChartsType | null = null
let observador: ResizeObserver | null = null
let saiu = false

function desenhar() {
  const s = serieDoGrafico(props.dias)
  const faixa = (name: string, data: (number | null)[], color: string, altura: number) => ({
    name,
    type: 'bar',
    yAxisIndex: 1,
    data: data.map((v) => (v === null ? null : altura)),
    barWidth: '100%',
    barGap: '-100%',
    itemStyle: { color },
    silent: true,
  })
  grafico?.setOption(
    {
      animation: false,
      grid: {
        left: 8,
        right: 16,
        top: 16,
        bottom: 8,
        outerBoundsMode: 'same',
        outerBoundsContain: 'axisLabel',
      },
      xAxis: { type: 'category', data: s.datas, axisLabel: { formatter: formatarData, hideOverlap: true } },
      yAxis: [
        { type: 'value', min: 0, minInterval: 1, axisLabel: { formatter: formatarNumero } },
        { type: 'value', min: 0, max: 1, show: false }, // só para as faixas
      ],
      series: [
        // Campanha: fundo na altura toda. Falta: faixa baixa. A posição diferencia, não só a cor.
        faixa('Campanha', s.campanha, 'rgba(215, 217, 0, 0.35)', 1),
        faixa('Faltou estoque', s.ruptura, '#c9126f', 0.07),
        {
          name: 'Estoque',
          type: 'line',
          data: s.estoque.map((value, i) => ({ value, symbolSize: s.isolados[i] ? 6 : 0 })),
          symbol: 'circle',
          connectNulls: false,
          itemStyle: { color: '#2659a5' },
          lineStyle: { width: 2 },
          z: 3,
        },
      ],
    },
    true,
  )
}

onMounted(async () => {
  try {
    const { init } = await import('@/graficos/echarts')
    if (saiu || !area.value) return
    grafico = init(area.value)
    desenhar()
    observador = new ResizeObserver(() => grafico?.resize())
    observador.observe(area.value)
  } catch {
    falhou.value = true
  }
})

watch(() => props.dias, desenhar)

onUnmounted(() => {
  saiu = true
  observador?.disconnect()
  grafico?.dispose()
})
</script>

<template>
  <p v-if="falhou" class="aviso">Não foi possível mostrar o gráfico. O resto da ficha continua valendo.</p>
  <template v-else>
    <ul class="legenda" aria-label="Legenda do gráfico">
      <li><span class="cor linha" aria-hidden="true" />Linha azul: estoque no fim do dia</li>
      <li><span class="cor falta" aria-hidden="true" />Faixa rosa embaixo: faltou estoque</li>
      <li><span class="cor campanha" aria-hidden="true" />Fundo amarelo: campanha</li>
    </ul>
    <div ref="area" class="grafico" aria-hidden="true" />
  </template>
</template>

<style scoped>
.grafico {
  width: 100%;
  min-width: 0;
  height: 16rem;
}

.legenda {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem 1rem;
  margin: 0;
  padding: 0;
  list-style: none;
  font-size: 0.8125rem;
}

li {
  display: flex;
  align-items: center;
  gap: 0.4rem;
}

.cor {
  flex: none;
  width: 0.875rem;
  height: 0.875rem;
}

.linha {
  height: 3px;
  background: #2659a5;
}

.falta {
  height: 0.4rem;
  background: #c9126f;
}

.campanha {
  border: 1px solid #767676;
  background: #f1f2a6;
}
</style>
