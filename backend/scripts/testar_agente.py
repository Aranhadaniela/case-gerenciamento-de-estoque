"""Teste real do agente, só com os dados fictícios de dados_exemplo/. Não usa banco e não grava nada.

Uso (dentro de backend/):
    python -m scripts.testar_agente --so-mostrar   # mostra o que seria enviado; não chama ninguém
    python -m scripts.testar_agente                # chama o modelo (IA_MODELO e IA_CHAVE no .env)
"""
import sys

from app.agente.cliente import ClienteIA
from app.agente.contexto import Contexto
from app.agente.erros import ErroDoAgente
from app.agente.execucao import MAXIMO_CHAMADAS, executar, primeiras_mensagens
from app.agente.mensagem import montar_mensagem
from app.agente.riscos import nome_dos_niveis
from app.config import obter_configuracoes
from scripts.ver_sku import entradas_da_pasta
from scripts.ver_totais import _reais


def _passo(p: dict) -> None:
    print(f"  [chamada {p['chamada']}] {p['ferramenta']}{'' if p['ok'] else ' (ERRO)'}: {p['resumo']}", flush=True)


def mostrar_resultado(r: dict, contexto: Contexto) -> None:
    print(f"\nStatus: {r['status']} | chamadas gastas: {r['chamadas']} de {MAXIMO_CHAMADAS}")
    if r["explicacao"]:
        print(r["explicacao"])
    if r["resumo"]:
        print(f"Resumo (IA): {r['resumo']}")
    for frase in r["resumo_do_app"]:
        print(f"Resumo (app): {frase}")
    nomes = dict(contexto.tabelas["fornecedores"][["fornecedor", "nome_fornecedor"]].itertuples(index=False))
    for n, d in enumerate(r["rascunhos"], start=1):
        print(f"\n=== Rascunho {n}: {d['fornecedor']} | {len(d['itens'])} itens | "
              f"{_reais(sum(i['valor'] for i in d['itens']))} ===")
        print(f"Justificativa (IA): {d['justificativa']}")
        for risco in d["riscos"]:
            print(f"Risco (app): {risco['sku']}. {risco['texto']}")
        for i in d["itens"]:
            extra = (f" | antecipada {i['dias_antecipados']} dias (era {i['data_original']}), custo "
                     f"{_reais(i['custo_antecipacao'])}") if i["dias_antecipados"] else ""
            print(f"  {i['id']}: {i['quantidade_unidades']} un, {_reais(i['valor'])}, chega {i['chegada_prevista']}{extra}")
        print("\n" + montar_mensagem(d["fornecedor"], nomes[d["fornecedor"]], d["data_pedido"],
                                     d["pedido_ao_fornecedor"], d["itens"]))
    for s in r["seguradas"]:
        print(f"\nSegurada {s['id']} ({_reais(s['valor'])}). Motivo (IA): {s['motivo']}")
    if r["recomendacao"]:
        x = r["recomendacao"]
        nome = nome_dos_niveis(x["niveis"])
        posicao = "MANTER O ATUAL" if x["em_uso"] else "MUDAR para"
        print(f"\nNível de serviço: {posicao} ({nome}) | capital {_reais(x['total']['capital'])} | margem perdida "
              f"em 90 dias {_reais(x['total']['margem_perdida_90d'])}")
        if x["niveis_do_simulador"]:
            print(f"O Simulador indica {nome_dos_niveis(x['niveis_do_simulador'])}, pelo maior ganho líquido.")
        for linha in x["comparacao_com_o_simulador"]:
            print(f"  (app) {linha}")
        autor = "(app)" if x["justificativa_do_app"] else "Opinião da IA:"
        print(f"{autor} {x['justificativa']}")


def principal(argv: list[str]) -> int:
    contexto = Contexto(*entradas_da_pasta())
    if "--so-mostrar" in argv:
        for m in primeiras_mensagens(contexto):
            print(f"--- {m['role']} ---\n{m['content']}")
        return 0
    cliente = ClienteIA.da_configuracao(obter_configuracoes())
    try:
        cliente.verificar()
        print(f"Modelo: {cliente.modelo}")
        resultado = executar(contexto, cliente, ao_passar=_passo)
    except ErroDoAgente as e:
        print(f"ERRO {e.codigo}: {e}")
        return 1
    mostrar_resultado(resultado, contexto)
    print("\nNada foi gravado.")
    return 0 if resultado["status"] == "concluida" else 1


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
