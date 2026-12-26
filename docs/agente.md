# O agente de IA em detalhe

[Voltar ao README](../README.md)

O agente prepara **rascunhos de pedidos de compra** para uma pessoa aprovar ou descartar. Não é um chat e **nada é
enviado a fornecedores**: aprovado, o rascunho vira um texto para copiar.

| Quem | Faz o quê |
|---|---|
| **Código** | Quantidades, datas, valores, orçamento, lote mínimo, antecipação e todas as conferências. |
| **Agente** | O que investigar, o que entra em cada pedido, o que antecipar ou segurar (e por quê), riscos e nível de serviço recomendado. |
| **Pessoa** | Aprova ou descarta. |

## Como ligar

Preencha `IA_MODELO` e `IA_CHAVE` no `.env`. O padrão de `IA_BASE_URL` é o Gemini; para o Groq, use
`https://api.groq.com/openai/v1` com um modelo e uma chave do Groq. O modelo precisa aceitar chamadas de ferramenta.
Sem essas variáveis o resto do app funciona igual.

Para experimentar sem banco e sem gravar nada, só com os dados fictícios:

```bash
python -m scripts.testar_agente --so-mostrar   # mostra a primeira mensagem; não chama ninguém
python -m scripts.testar_agente                # chama o modelo e mostra passos, chamadas e rascunhos
```

Pela API, o agente só envia dados à IA se **as duas** condições valerem:

1. quem publica o app ligou `IA_PERMITIR_DADOS_PROPRIOS=true`, depois de escolher um serviço de IA adequado aos dados
   (padrão: `false`, e a resposta é `409 dados_proprios_bloqueados`, mesmo com confirmação);
2. a pessoa confirmou naquele pedido, com `{"confirmo_envio_ia": true}` (senão, `409 confirmacao_necessaria`).

`GET /api/situacao` informa `agente.configurado` e `agente.liberado`, para a tela saber o que mostrar.

Use `POST /api/agente/rodadas`, depois as rotas de rascunho (ver [Rotas](arquitetura.md#rotas-da-api)). As tabelas novas
(`rodadas_agente`, `rascunhos_pedido`, `itens_rascunho`, `uso_agente`, `travas`) são criadas quando a API sobe.

## O que é enviado ao modelo

Códigos de SKU e de fornecedor, classe, datas, números e códigos fixos do app (grupo, alerta, motivo). **Não** vão
marca, descrição, categoria, nome de fornecedor, nome de campanha, número de pedido (`po_id`) nem observações
digitadas. Os códigos vêm dos CSVs e o modelo é instruído a tratá-los como dado.

## Regras

- Cada sugestão tem um id estável, `SKU#ordem`. O agente não muda quantidade nem valor.
- Só entram sugestões dentro do orçamento, do fornecedor do rascunho, e que não estejam em outro rascunho nem aprovadas
  para os mesmos dados. A segunda compra de um SKU exige a primeira em um rascunho ou aprovada.
- Toda compra "agora" termina em um rascunho ou segurada com motivo.
- **Antecipação:** só entram compras "próximas" com data limite dentro do período de revisão, contado do primeiro dia.
  A data do pedido passa a ser o primeiro dia, a chegada é recalculada (data do pedido + prazo arredondado para cima) e
  a quantidade não muda. Custo de antecipar = valor × custo anual de manter estoque × dias antecipados ÷ 365.
- O pedido de antecipação ao fornecedor só vale se algum item chega depois de o estoque acabar. A mensagem pede a
  entrega antes dessa data ou, se ela não é posterior à data do pedido, "o quanto antes".
- Textos do agente não têm algarismos, a não ser em códigos de SKU e de fornecedor. Quantidades **por extenso não são
  detectadas**: o modelo só é instruído a não escrevê-las.
- Antes de concluir, o agente lê os cenários do simulador e **toma posição sobre o nível de serviço**: outro cenário, ou
  manter o atual, com um porquê que fale de caixa e de risco de falta. O app recusa a conclusão sem isso. A conferência
  do porquê é simples (procura palavras sobre as duas coisas); se o argumento é bom, quem julga é a pessoa.
- O agente recebe qual cenário o Simulador recomenda (maior ganho líquido). Se a posição dele for outra, a tela e o
  script mostram essa indicação em uma linha escrita pelo código, e as instruções pedem que ele explique a diferença.
  Das compras fora do orçamento, ele recebe só a contagem por motivo.
- **Fatos vêm do código.** O app monta os riscos verdadeiros de cada compra (chega depois da falta; folga de até 3
  dias; prazo que varia 30% ou mais da média; fornecedor com pedido atrasado; depende da compra anterior; mínimo de compra
  muito alto para a venda; pouco histórico). O agente só escolhe quais mostrar, pelo código. Também são escritos pelo app: a frase do
  principal risco (escolhido pelo agente), o aviso sobre compras fora do orçamento e a comparação em números entre a
  escolha do agente e a do Simulador. A tela e o script separam o que o app calculou do que a IA escreveu.
- Justificativas, motivos e resumo que dizem quando o estoque acaba são recusados (conferência por palavras, que não
  pega todas as formas).
- No máximo **6 chamadas** ao modelo por rodada (a nova tentativa após falha temporária conta). Se acabarem, a rodada
  fica `incompleta`. Os rascunhos já montados são gravados para revisão e substituem só os pendentes que repetem alguma
  compra deles; sem rascunho montado, nada muda. Outros erros do provedor no meio da rodada não gravam nada.
- **Limites** nas últimas 24 horas: `IA_RODADAS_POR_ESPACO_DIA` e `IA_RODADAS_POR_DIA` (`429`). Só conta a rodada que
  chegou a chamar o modelo, mesmo que depois falhe.
- **Uma rodada por vez em cada espaço**, marcada no banco (vale entre processos). A marca vence 5 minutos após a última chamada.
  Durante a rodada também não se aprova nem descarta.
- Uma rodada concluída substitui os rascunhos ainda não aprovados. Um aprovado pode ser descartado (desfazer), a não
  ser que outra compra aprovada do mesmo SKU dependa dele.
- Um pedido aprovado continua guardado depois de uma nova rodada: vem em `aprovados_anteriores`, do mais recente para o
  mais antigo. Com os mesmos dados e parâmetros, as compras dele aparecem como **já aprovadas** em Compras, na ficha, na
  Visão geral e na planilha. Se algo mudou, não há como ligá-lo às novas sugestões, e a tela Compras avisa.
- Se os dados ou parâmetros mudam: durante a rodada, `409 dados_mudaram_durante_rodada` e nada é gravado; depois dela,
  `409 rascunho_desatualizado`.

Erros do provedor: `503 ia_nao_configurada`, `429 ia_limite_atingido`, `502 ia_indisponivel`. Nesses casos nenhuma rodada nem
rascunho é gravado (mas, se o modelo foi chamado, a rodada conta no limite).
