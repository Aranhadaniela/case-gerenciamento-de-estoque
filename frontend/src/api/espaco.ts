import { chamar } from './cliente'

export function apagarEspaco(): Promise<void> {
  return chamar<void>('/api/espaco', { method: 'DELETE' })
}
