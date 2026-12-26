// Segura o que descartaria mudanças não salvas: sair da tela, ou o que a tela pedir.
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

  /** Sem nada a perder, responde na hora; senão, pergunta na própria página. */
  function confirmar(): Promise<boolean> {
    if (!mudou.value) return Promise.resolve(true)
    responder.value?.(false) // um pedido anterior que ficou sem resposta
    perguntando.value = true
    return new Promise<boolean>((resolver) => (responder.value = resolver))
  }

  // Troca de tela: a navegação fica esperando a resposta.
  onBeforeRouteLeave(() => confirmar())

  // Fechar ou recarregar a aba: só o aviso do próprio navegador é possível.
  const avisarAoFechar = (evento: BeforeUnloadEvent) => {
    if (mudou.value) evento.preventDefault()
  }
  onMounted(() => window.addEventListener('beforeunload', avisarAoFechar))
  onUnmounted(() => window.removeEventListener('beforeunload', avisarAoFechar))

  return { perguntando, decidir, confirmar }
}
