# Arquitetura, rotas e decisões

[Voltar ao README](../README.md)

## Arquitetura

Uma única aplicação, em camadas. Cada camada só fala com a de baixo.

```mermaid
flowchart TD
    C[Cliente: /docs ou frontend] -->|HTTP /api| R[rotas]
    R --> S[servicos]
    S --> RE[repositorios]
    S --> CA[calculo]
    S --> D[dados]
    RE --> DB[(PostgreSQL)]
    M[modelos] -.tabelas.-> RE
    E[esquemas] -.formato das respostas.-> R
```

| Camada (`backend/app/`) | Papel |
|---|---|
| `rotas/` | Recebe o pedido HTTP, chama **um** serviço e devolve a resposta. Sem regra de negócio. |
| `servicos/` | Junta as peças: carrega do banco, chama o cálculo, monta a resposta, controla a transação (`commit`/`rollback`). |
| `agente/` | Agente de IA: cliente do modelo, ferramentas, conferências e ciclo. Não fala com o banco. |
| `calculo/` | Funções **puras** de pandas com as regras (ABC, demanda, compras...). Não conhecem banco, arquivos nem HTTP. |
| `dados/` | Leitura dos CSVs, validação (reúne **todos** os erros) e limpeza (com alertas). |
| `repositorios/` | **Único** lugar que fala com o banco. |
| `modelos/` | Definição das tabelas (SQLAlchemy). |
| `esquemas/` | Formato de cada resposta e entrada (Pydantic). Garante que nunca saia `NaN` no JSON. |

Arquivos soltos: `main.py` (monta a aplicação, CORS e erros), `servidor.py` (sobe a API), `config.py` (lê o `.env`),
`banco.py` (conexão), `dependencias.py` (conexão com o banco em cada pedido), `erros_api.py` (formato de erro),
`documentacao.py` (textos do `/docs`).
Fora de `app/`: `scripts/` (comandos de terminal) e `tests/`.

**Por que o cálculo é separado do banco:** uma função pura recebe tabelas e devolve tabelas. Assim ela pode ser testada com
meia dúzia de linhas escritas à mão, conferida com lápis e papel, e rodar igual na API, nos scripts e nos testes.

**Por que os resultados não são salvos:** o que o app mostra sempre bate com os dados e os parâmetros **de agora**. Não há risco
de olhar um número velho depois de mudar um parâmetro, e não há tabela de resultados para manter em dia. O preço é recalcular a
cada chamada (com centenas de SKUs, pode levar alguns segundos, sobretudo no simulador). Além dos dados carregados, só o que as pessoas **decidem** é
gravado (parâmetros, campanhas, decisões do estoque parado e rodadas e rascunhos do agente), sempre por espaço.

## Rotas da API

Todas têm o prefixo `/api` e **nenhuma exige login** (ver [Segurança](seguranca.md)). Os erros seguem sempre o formato `{"codigo", "mensagem", "detalhes"}`.

| Método e caminho | O que faz |
|---|---|
| `GET /api/saude` | Confere se o app e o banco respondem (healthcheck). |
| `GET /api/situacao` | O que este visitante vê: dados, parâmetros, data de referência, última carga, o `espaco` (`expira_em`, `expirado`) e o `agente` (`configurado`, `liberado`). Sempre responde. |
| `DELETE /api/espaco` | Apaga tudo o que é deste visitante e o cookie. Responde `204`, mesmo sem espaço. |
| `POST /api/dados` | Recebe os 5 CSVs (campos `skus`, `vendas`, `estoque`, `compras`, `fornecedores`) e passa a usá-los **neste espaço**. Com qualquer erro, `422` com a situação dos 5 arquivos (`ok`, `com_erro`, `nao_conferido`) e nada é gravado. |
| `POST /api/dados/exemplo` | Carrega os dados fictícios neste espaço (a demonstração) e grava os parâmetros de exemplo, se ainda não houver parâmetros. Só vale para quem não tem dados: senão, `409 dados_ja_carregados`. |
| `GET /api/dados/exemplo` | Baixa o zip com os 5 CSVs fictícios e o `LEIA-ME.txt`. |
| `GET /api/parametros` | Parâmetros atuais. Sem nada gravado: `definidos: false`. |
| `PUT /api/parametros` | Grava os parâmetros e as campanhas (percentuais como fração: 0,12 = 12%). |
| `GET /api/visao-geral` | Capital em estoque dividido sem sobreposição (`skus_sem_leitura` conta os produtos sem leitura de estoque, fora da conta), estoque parado, rupturas, compras do grupo "agora" ainda não aprovadas (`ja_aprovadas` conta as demais) e SKUs no ponto de pedido. |
| `GET /api/compras-sugeridas` | Plano de 90 dias. Filtros: `fornecedor`, `categoria`, `classe`, `grupo` (`agora`, `proximas`, `fora_do_orcamento`). O filtro vale **depois** do orçamento. Cada sugestão informa `ja_aprovada`; `pedidos_aprovados_antes_da_mudanca` conta os aprovados que já não dá para ligar às sugestões. |
| `GET /api/compras-sugeridas/planilha` | Planilha `.xlsx` com o plano completo (sem filtros): Resumo, O que comprar, Fora do orçamento, Estoque parado, Como foi calculado e Detalhes. O que já foi aprovado não soma em pedir agora nem em programar. |
| `GET /api/rupturas` | Venda perdida por ruptura. `periodo`: `90d` (padrão) ou `historico`; mesmos filtros de fornecedor, categoria e classe. |
| `GET /api/estoque-parado` | Itens parados e sem dados para avaliar. Filtros: `fornecedor`, `categoria`, `classe`, `motivo`, `decisao` (`para_decidir` ou `decididos`). |
| `PUT /api/estoque-parado/{sku}` | Grava a decisão (`pendente`, `em_analise` ou `decidido`) e uma observação. |
| `GET /api/skus` | Lista curta de todos os SKUs (a busca fica no frontend). |
| `GET /api/skus/{sku}` | Passo a passo do cálculo, situação do estoque, sugestões e série diária. `periodo`: `90d` (padrão) ou `historico`. |
| `GET /api/simulador` | Compara níveis de serviço. `nivel` opcional, como fração (por exemplo `0.975`). |
| `POST /api/agente/rodadas` | Com `{"confirmo_envio_ia": true}`, roda o agente de IA e devolve a rodada com os rascunhos. Uma por vez. |
| `GET /api/agente/rodadas/ultima` | Última rodada (passos, rascunhos, seguradas, recomendação, resumo e `aprovados_anteriores`: os pedidos aprovados em rodadas anteriores) ou `null`. |
| `PUT /api/agente/rascunhos/{id}` | `{"status": "aprovado"}` ou `"descartado"`. |
| `GET /api/agente/rascunhos/{id}/mensagem` | Texto do pedido para copiar. |

Códigos de erro mais comuns: `403 origem_nao_permitida`, `404 sku_nao_encontrado`,
`409 dados_nao_carregados`, `parametros_ausentes` ou `parametros_fora_dos_limites` (valor antigo que
impede o cálculo: corrija em Parâmetros), `413 arquivo_grande_demais`, `422 entrada_invalida` (e `arquivos_invalidos`
no envio de dados), `409 envio_em_andamento`, `espaco_apagado` ou `dados_ja_carregados`, `429 limite_rodadas_espaco` ou `limite_rodadas_total`, `503 limite_de_espacos`,
`500 erro_interno`. Toda resposta de `/api` sai com `Cache-Control: no-store`. A lista completa de campos de cada resposta está em `/docs`.

## Regras de cálculo (resumo)

Fórmulas completas, exemplos numéricos e casos especiais estão em **[calculos.md](calculos.md)**.
As datas e os limites (90 dias, 180 dias, 30 dias válidos...) estão em `backend/app/calculo/constantes.py`.

| Regra | Em uma frase |
|---|---|
| **Classe ABC** | Ordena os SKUs pela receita dos últimos 180 dias: A até 80% do acumulado, B até 95%, C o resto (sem receita é C). |
| **Demanda** | Média diária de venda nos dias normais dos últimos 90 dias (fora ruptura, ajustes e campanhas), com desvio amostral. |
| **Prazo de entrega** | Média dos dias entre pedido e recebimento: do SKU se tem 5 pedidos recebidos ou mais, senão do fornecedor. |
| **Estoque de segurança** | `z × √(L·σd² + d²·σL²)`: folga contra vendas acima do normal e atrasos, conforme o nível de serviço da classe. |
| **Ponto de pedido** | `d × L + estoque de segurança`: abaixo disso, é hora de pedir. |
| **Ruptura** | Nos dias sem estoque, vendas perdidas = demanda média dos dias vizinhos menos o que vendeu. É estimativa. |
| **Estoque parado** | Descontinuado com estoque, sem venda há 90 dias ou mais, ou cobertura acima do limite; calcula excedente, custo anual e preço mínimo. |
| **Compras** | Simula 90 dias e, quando o estoque projetado chega ao ponto de pedido, sugere comprar o que cobre prazo, revisão e segurança. |
| **Orçamento** | Compra primeiro o que protege mais margem por real gasto, até o orçamento acabar. |
| **Simulador** | Para cada nível de serviço, calcula capital em segurança, custo anual e margem perdida, e compara com 90%. |

## Decisões e limites

**Por que essas escolhas**

- **Uma aplicação só, sem filas nem microsserviços:** o volume (centenas de SKUs) cabe em um processo; menos peças, menos erros.
- **Banco PostgreSQL e tabelas criadas automaticamente** (`create_all`): simples de instalar. Não há migrações: se uma tabela existente
  ganhar uma coluna em uma versão futura, será preciso recriar o banco (`scripts.recriar_banco`) ou ajustá-lo à mão.
- **Cálculo em funções puras:** testável com poucas linhas e fácil de conferir (ver [Arquitetura](#arquitetura)).
- **Cálculo sempre refeito, nunca salvo** (o agente salva rascunhos, que são documentos): ver [Arquitetura](#arquitetura).
- **Sem login:** fora do escopo, para manter o app pequeno (ver [Segurança](seguranca.md)).

**O que são estimativas** (e não fatos)

- **Receita e margem perdidas:** supõem que a demanda do dia de ruptura seria a média dos dias vizinhos. Em campanha, fica subestimada.
- **Fator de campanha:** vem do comportamento do ano anterior; sem histórico, vale 1.
- **Plano de compras:** supõe que **todas** as sugestões serão compradas, e o orçamento é aplicado depois. Pedidos em aberto não
  consomem o orçamento.
- **Simulador:** supõe demanda e atrasos com distribuição normal, usa a demanda sem campanhas e mede só o capital do estoque de
  segurança. A margem perdida é para **comparar** cenários, não uma previsão. Não mistura "dentro do orçamento" (90 dias) com margem anual.
- **SKUs no ponto de pedido ou abaixo** (visão geral) usam o ponto de pedido fixo e podem diferir do grupo "agora" das compras,
  que considera campanhas e orçamento.

**Limites conhecidos**

- **SKU com barra (`/`)**: o envio aceita, mas a ficha do produto não abre e a decisão do estoque parado não é gravada,
  porque o código vai no endereço da API. Evite `/` no código do SKU.

**O que ficou de fora**

- **Login e controle de acesso** (o cookie só separa os espaços).
- **Filas e tarefas em segundo plano.**
- **Integração com ERP** (os dados entram por CSV).
- Cache e paginação (as listas vêm inteiras) e migrações de banco.

## Um espaço por visitante

- **Sem cookie:** não há dados. Só ler não grava nada.
- **Primeira mudança** (parâmetros ou envio de CSVs): o app cria o espaço e grava o cookie `espaco`. Pedido recusado não
  cria nada.
- **Enviar CSVs:** cria um conjunto novo e apaga o anterior do espaço na mesma transação; com erro, nada muda. Parâmetros e
  decisões continuam, e os rascunhos não aprovados ficam desatualizados. Um envio por vez em cada espaço
  (`409 envio_em_andamento`).
- **Validade:** `ESPACO_HORAS` desde o último uso (gravado no máximo a cada 5 minutos). Cookie inválido ou vencido vale como
  nenhum, sem erro. Os vencidos são apagados quando alguém cria um espaço ou envia dados (não há agendador).
- **Lotação:** até `LIMITE_ESPACOS_COM_DADOS` espaços com CSVs; depois, `503 limite_de_espacos`. Ninguém ativo é apagado.
- **Apagar:** `DELETE /api/espaco` apaga dados, parâmetros, decisões, rascunhos e o cookie. Fica só a contagem de rodadas do
  agente (número do espaço e hora, por 24 horas), para o limite total. Durante um envio ou uma rodada, responde `409`.

**No banco:** `conjuntos_dados` e `espacos` (hash do cookie, conjunto em uso, criação, último uso). As tabelas de dados e
`ultima_carga` têm `conjunto_id`; parâmetros, campanhas, decisões e agente têm `espaco_id`. Só os `repositorios/` filtram
por esses campos, e eles são argumentos obrigatórios.

**Tamanho de referência:** 500 SKUs e 366 mil linhas levaram cerca de 16 s para enviar e ocupam cerca de 37 MB.
