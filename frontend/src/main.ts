import { createApp } from 'vue'
import App from './App.vue'
import rotas from './rotas'
import './estilos/fontes.css'
import './estilos/base.css'

createApp(App).use(rotas).mount('#app')
