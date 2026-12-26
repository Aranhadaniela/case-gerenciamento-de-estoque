// Só o que o gráfico usa. Este arquivo é carregado sob demanda: o echarts fica fora do resto do app.
import { BarChart, LineChart } from 'echarts/charts'
import { GridComponent } from 'echarts/components'
import { init, use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'

use([LineChart, BarChart, GridComponent, CanvasRenderer])

export { init }
