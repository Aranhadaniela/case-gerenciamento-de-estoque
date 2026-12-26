// Segura a saída da tela quando há mudanças não salvas.
import { onMounted, onUnmounted, ref, shallowRef, type Ref } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'

export function useSaidaSemSalvar(mudou: Readonly<Ref<boolean>>) {
  const perguntando = ref(false)
  const responder = shallowRef<((sair: boolean) => void) | null>(null)

  function decidir(sair: boolean) {
    responder.value?.(sair)
    responder.value = null
    perguntando.value = false
  }

  // Troca de tela: a navegação fica esperando a resposta dada na própria página.
  onBeforeRouteLeave(() => {
    if (!mudou.value) return true
    responder.value?.(false) // um pedido anterior que ficou sem resposta
    perguntando.value = true
    return new Promise<boolean>((resolver) => (responder.value = resolver))
  })

  // Fechar ou recarregar a aba: só o aviso do próprio navegador é possível.
  const avisarAoFechar = (evento: BeforeUnloadEvent) => {
    if (mudou.value) evento.preventDefault()
  }
  onMounted(() => window.addEventListener('beforeunload', avisarAoFechar))
  onUnmounted(() => window.removeEventListener('beforeunload', avisarAoFechar))

  return { perguntando, decidir }
}
