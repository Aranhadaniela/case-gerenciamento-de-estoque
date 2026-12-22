"""Textos do Swagger (/docs): introdução da API e descrição dos grupos de rotas."""

DESCRICAO = """
Ajuda a decidir o que fazer com o estoque. Tudo é recalculado na hora a partir dos dados carregados (os rascunhos do agente são salvos).

### Um espaço por visitante
O app abre vazio. Na primeira mudança ele cria um espaço só seu (cookie `espaco`), que vence depois de um tempo sem
uso. Ninguém vê nem muda os dados de outro. `DELETE /api/espaco` apaga tudo o que é seu.

### Como usar
1. `POST /api/dados` com os 5 CSVs.
2. `PUT /api/parametros` (também pode vir antes do envio).
3. Consulte as demais rotas.

### Erros
Sempre no formato `{"codigo", "mensagem", "detalhes"}`. Qualquer rota pode responder `500 erro_interno`.

### Convenções
Datas em `AAAA-MM-DD`. Percentuais são frações (0,12 = 12%). Valor desconhecido é `null`, nunca zero.
"""

GRUPOS = [
    {"name": "situação", "description": "O que já foi carregado."},
    {"name": "espaço", "description": "O espaço deste visitante."},
    {"name": "dados", "description": "Envio dos CSVs."},
    {"name": "parâmetros", "description": "Orçamento, níveis de serviço, custos e campanhas."},
    {"name": "visão geral", "description": "Resumo do capital, das rupturas e das compras."},
    {"name": "compras", "description": "Sugestões de compra para 90 dias."},
    {"name": "rupturas", "description": "Venda perdida por falta de produto (estimativa)."},
    {"name": "estoque parado", "description": "Itens sem giro e a decisão sobre cada um."},
    {"name": "SKUs", "description": "Lista de produtos e o passo a passo do cálculo."},
    {"name": "simulador", "description": "Custo e proteção de cada nível de serviço."},
    {"name": "agente", "description": "Rascunhos de pedidos de compra preparados por IA, para aprovar ou descartar."},
]
