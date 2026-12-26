"""Regressões: entradas extremas são recusadas com mensagem, nunca viram erro 500."""
import io

import pytest
from openpyxl import Workbook
from pydantic import ValidationError

from app.dados.leitor import ARQUIVOS
from app.esquemas.estoque_parado import DecisaoEntrada
from app.esquemas.parametros import Parametros
from app.servicos import carga_dados, espacos, planilha
from app.servicos.excecoes import EnvioEmAndamento, EspacoApagado
from tests.auxiliares import conteudos_validos
from tests.auxiliares_api import criar_cliente, parametros_de_exemplo


def motivos(**trocas) -> str:
    _, erros, _ = carga_dados.processar(conteudos_validos(**trocas))
    return " | ".join(e.motivo for e in erros)


def sku(**troca):
    linha = {"sku": "A", "marca": "m", "descricao": "d", "categoria": "c", "status": "ativo",
             "custo_unitario": "2.50", "preco_venda": "5.00", "fornecedor": "F1", "unidade_compra": "un",
             "moq": "10"} | troca
    return tuple(linha.values())


@pytest.mark.parametrize("estoque", [[], [("A", "2025-01-01", -1)]])
def test_sem_leitura_de_estoque_valida_recusa(estoque):
    assert "nenhuma leitura de estoque válida" in motivos(estoque=estoque)


@pytest.mark.parametrize("troca, esperado", [
    ({"custo_unitario": "0.00004"}, "custo_unitario deve ser pelo menos 0.0001"),
    ({"preco_venda": "1e20"}, "preco_venda é grande demais"),
    ({"moq": "999999999999999999999999"}, "moq é grande demais"),
    ({"moq": "3000000000"}, "moq é grande demais"),
    ({"moq": "200000000", "unidade_compra": "cx 12 un"}, "moq é grande demais"),
    ({"descricao": "x" * 1001}, "descricao passa de 1000 caracteres"),
    ({"marca": "a\x01b"}, "caractere de controle em marca"),
])
def test_valores_de_sku_fora_do_limite(troca, esperado):
    assert esperado in motivos(skus=[sku(**troca)])


def test_quantidade_em_caixa_que_estoura_depois_de_converter():
    compra = ("P1", "F1", "A", "2025-01-01", "2025-01-01", 200_000_000, "cx 12 un")
    assert "quantidade é grande demais" in motivos(compras=[compra])


MAXIMO = 2_147_483_647


def saldo(compras, leitura=MAXIMO, vendas=(), fim="2025-01-05"):
    """Leitura só em 01/01: os dias seguintes, até `fim`, saem da conta."""
    _, erros, _ = carga_dados.processar(conteudos_validos(
        estoque=[("A", "2025-01-01", leitura)], compras=compras,
        vendas=[("B", fim, 0, "0"), *vendas]))
    return [(e.arquivo, e.linha, e.motivo) for e in erros]


def compra(dia, quantidade, unidade="un", po="P1"):
    return (po, "F1", "A", "2025-01-01", dia, quantidade, unidade)


GRANDE_DEMAIS = [("compras.csv", None, "saldo de estoque calculado grande demais")]


def test_saldo_calculado_que_nao_cabe_no_banco():
    compras = [compra("2025-01-02", 2_000_000_000, po=f"P{i}") for i in range(2)]
    assert saldo(compras, leitura=10) == GRANDE_DEMAIS


def test_saldo_no_limite_com_recebimento_e_venda_no_mesmo_dia_e_aceito():
    assert saldo([compra("2025-01-02", 100)], vendas=[("A", "2025-01-02", 100, "1")]) == []


def test_saldo_que_passa_do_limite_em_um_dia_e_recusado_mesmo_que_caia_depois():
    compras = [compra("2025-01-02", 1)]
    assert saldo(compras, vendas=[("A", "2025-01-03", 1000, "1")]) == GRANDE_DEMAIS


def test_recebimentos_vendidos_entre_um_e_outro_nao_se_somam():
    compras = [compra("2025-01-02", 100, po="P1"), compra("2025-01-04", 100, po="P2")]
    vendas = [("A", "2025-01-02", 100, "1"), ("A", "2025-01-03", 100, "1"), ("A", "2025-01-04", 100, "1")]
    assert saldo(compras, leitura=MAXIMO - 100, vendas=vendas) == []


def test_saldo_com_compra_em_caixa():
    assert saldo([compra("2025-01-02", 1, "cx 12 un")], leitura=MAXIMO - 12) == []
    assert saldo([compra("2025-01-02", 1, "cx 12 un")], leitura=MAXIMO - 11) == GRANDE_DEMAIS


def test_recebimento_em_dia_com_leitura_nao_entra_na_conta():
    assert saldo([compra("2025-01-01", 100)]) == []


@pytest.mark.parametrize("valor", ["1.2345", "1.23450000", "2.5000000000", "0.0001", "9999999999.9999",
                                   "123456789.1234", "1000000.00000000", "1e3"])
def test_ate_quatro_casas_e_aceito(valor):
    assert motivos(skus=[sku(custo_unitario=valor, preco_venda=valor)], estoque=[("A", "2025-01-01", 1)],
                   vendas=[("A", "2025-01-02", 1, valor)]) == ""


@pytest.mark.parametrize("campo, valor", [
    ("custo_unitario", "1.23456"), ("preco_venda", "1.23456"), ("receita", "1.23456"),
    ("receita", "0.00001"), ("preco_venda", "123456789.12345"), ("custo_unitario", "1000000.00001"),
])
def test_mais_de_quatro_casas_e_recusado(campo, valor):
    if campo == "receita":
        trocas = {"vendas": [("A", "2025-01-02", 1, "5.00"), ("A", "2025-01-01", 1, valor)]}
        onde = ("vendas_diarias.csv", 3)
    else:
        trocas, onde = {"skus": [sku(**{campo: valor}),
                                 ("B", "m", "d", "c", "ativo", "1", "2", "F1", "un", "1")]}, ("skus.csv", 2)
    tabelas, erros, _ = carga_dados.processar(conteudos_validos(**trocas))
    assert tabelas is None
    assert [(e.arquivo, e.linha, e.campo, e.motivo, e.como_corrigir) for e in erros] == [
        (*onde, campo, f"{campo} tem mais de 4 casas decimais",
         f"Arredonde {campo} para no máximo 4 casas decimais.")]


def test_datas_fora_do_intervalo_e_historico_longo():
    assert "data fora do intervalo" in motivos(estoque=[("A", "1999-12-31", 1)])
    assert "histórico com mais de" in motivos(estoque=[("A", "2000-01-01", 1), ("A", "2025-01-02", 1)])


def test_cabecalho_repetido_e_byte_nulo():
    conteudos = conteudos_validos()
    conteudos["fornecedores.csv"] = b"fornecedor,nome_fornecedor, fornecedor\nF1,Um,F2\n"
    conteudos["skus.csv"] += b"\x00"
    _, erros, _ = carga_dados.processar(conteudos)
    assert {"coluna repetida: fornecedor", "arquivo tem bytes nulos"} <= {e.motivo for e in erros}


@pytest.mark.parametrize("troca", [
    {"orcamento_90_dias": float("inf")}, {"orcamento_90_dias": 1e20}, {"orcamento_90_dias": 0.00001},
    {"limite_cobertura_dias": 3651}, {"periodo_revisao_dias": 3651},
    {"campanhas": [{"nome": "   ", "inicio": "2026-01-01", "fim": "2026-01-02"}]},
    {"campanhas": [{"nome": "a\x00", "inicio": "2026-01-01", "fim": "2026-01-02"}]},
    {"campanhas": [{"nome": "x" * 201, "inicio": "2026-01-01", "fim": "2026-01-02"}]},
    {"campanhas": [{"nome": "antiga", "inicio": "0001-01-01", "fim": "0001-01-02"}]},
    {"campanhas": [{"nome": "c", "inicio": "2026-01-01", "fim": "2026-01-02"}] * 51},
])
def test_parametros_extremos_recusados(troca):
    with pytest.raises(ValidationError):
        Parametros(**parametros_de_exemplo(**troca))


def test_observacao_com_byte_nulo():
    with pytest.raises(ValidationError):
        DecisaoEntrada(status="pendente", observacao="a\x00")


@pytest.mark.parametrize("valor", ["=1+1", "  =1+1", "\t=1+1", "\rx", "|cmd"])
def test_planilha_grava_como_texto(valor):
    assert planilha._escrever(Workbook().active, 1, 1, valor).data_type == "s"


def test_trava_de_espaco_apagado(sessao):
    with pytest.raises(EspacoApagado), espacos.trava(sessao, 999_999, "envio", EnvioEmAndamento):
        pass


def test_cabecalhos_defensivos(motor_teste):
    r = criar_cliente(motor_teste).get("/api/situacao")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["Referrer-Policy"] == "no-referrer"


def test_envio_com_casas_demais_nao_grava_nada(motor_teste):
    cliente = criar_cliente(motor_teste)
    conteudos = conteudos_validos(skus=[sku(custo_unitario="1.23456")], estoque=[("A", "2025-01-01", 1)])
    arquivos = {nome: (arq, conteudos[arq], "text/csv") for nome, (arq, _) in ARQUIVOS.items()}
    r = cliente.post("/api/dados", files=arquivos)
    assert r.status_code == 422 and r.json()["codigo"] == "arquivos_invalidos"
    assert "custo_unitario tem mais de 4 casas decimais" in r.text
    assert cliente.get("/api/situacao").json()["tem_dados"] is False
