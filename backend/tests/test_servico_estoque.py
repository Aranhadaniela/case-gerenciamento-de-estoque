"""Serviço de parâmetros de estoque: com os dados de exemplo e com o banco de teste."""
import numpy as np
import pandas as pd
import pytest

from app.dados.leitor import ARQUIVOS
from app.servicos import carga_dados, parametros_estoque, parametros_servico
from app.servicos.excecoes import DadosNaoCarregados, ParametrosAusentes
from scripts import ver_sku
from scripts.gerar_exemplo import PASTA_PADRAO


@pytest.fixture(scope="module")
def entradas():
    conteudos = {arq: (PASTA_PADRAO / arq).read_bytes() for arq, _ in ARQUIVOS.values()}
    tabelas, erros, _ = carga_dados.processar(conteudos)
    assert erros == []
    return tabelas, parametros_servico.parametros_de_json((PASTA_PADRAO / "parametros.json").read_bytes())


def test_exemplo_uma_linha_por_sku_com_classes_e_niveis(entradas):
    t, ref = parametros_estoque.calcular_de_tabelas(*entradas)
    assert len(t) == 30 and t["sku"].is_unique
    assert set(t["classe"]) == {"A", "B", "C"}
    assert t.groupby("classe")["nivel_servico"].nunique().eq(1).all()
    assert str(ref.date()) == "2026-06-30"


def test_exemplo_descontinuados_nunca_tem_ponto_de_pedido(entradas):
    t, _ = parametros_estoque.calcular_de_tabelas(*entradas)
    desc = t[t["status"] == "descontinuado"]
    assert len(desc) > 0 and desc["ponto_pedido"].isna().all()
    assert desc["demanda_diaria"].notna().all()


def test_exemplo_ativo_com_demanda_conhecida_tem_ponto_maior_que_zero(entradas):
    t, _ = parametros_estoque.calcular_de_tabelas(*entradas)
    ativos = t[(t["status"] == "ativo") & (t["demanda_diaria"] > 0)]
    assert (ativos["ponto_pedido"] > 0).all()
    assert (ativos["ponto_pedido"] >= ativos["demanda_diaria"] * ativos["lead_time"] - 1e-9).all()


def test_exemplo_sku_sem_vendas_tem_demanda_zero_e_sem_erro(entradas):
    t, _ = parametros_estoque.calcular_de_tabelas(*entradas)
    r = t.set_index("sku").loc["SKU-029"]  # cenário "sem_vendas" do gerador
    assert r["demanda_diaria"] == 0 and r["estoque_seguranca"] == 0 and r["ponto_pedido"] == 0


def test_ver_sku_roda_com_o_exemplo(entradas, capsys):
    assert ver_sku.mostrar("SKU-001", *entradas) == 0
    saida = capsys.readouterr().out
    assert all(p in saida for p in ("PASSO 1", "PASSO 2", "PASSO 3", "PASSO 4", "PASSO 5"))
    assert ver_sku.mostrar("NAO-EXISTE", *entradas) == 1


def test_ver_sku_explica_descontinuado_e_sem_dados(entradas, capsys):
    ver_sku.mostrar("SKU-027", *entradas)
    assert "descontinuado nunca recebe" in capsys.readouterr().out


# --- com banco ---
def test_calcular_sem_dados_levanta_erro_claro(sessao, escopo):
    with pytest.raises(DadosNaoCarregados, match="dados ainda não foram carregados"):
        parametros_estoque.calcular(sessao, escopo)


def test_calcular_sem_parametros_levanta_erro_claro(sessao, escopo):
    conteudos = {p.name: p.read_bytes() for p in PASTA_PADRAO.glob("*.csv")}
    carga_dados.carregar(conteudos, sessao, escopo.conjunto_id)
    with pytest.raises(ParametrosAusentes, match="parâmetros ainda não foram definidos"):
        parametros_estoque.calcular(sessao, escopo)


def test_resultado_do_banco_e_igual_ao_dos_arquivos(sessao, escopo, entradas):
    conteudos = {p.name: p.read_bytes() for p in PASTA_PADRAO.glob("*.csv")}
    carga_dados.carregar(conteudos, sessao, escopo.conjunto_id)
    parametros_servico.salvar(sessao, escopo.espaco_id, entradas[1])
    do_banco, ref_banco = parametros_estoque.calcular(sessao, escopo)
    dos_arquivos, ref = parametros_estoque.calcular_de_tabelas(*entradas)
    assert ref_banco == ref
    a = do_banco.sort_values("sku").reset_index(drop=True)
    b = dos_arquivos.sort_values("sku").reset_index(drop=True)
    for coluna in ("classe", "fonte_lead_time", "dias_validos"):
        assert list(a[coluna]) == list(b[coluna])
    for coluna in ("demanda_diaria", "lead_time", "estoque_seguranca", "ponto_pedido"):
        np.testing.assert_allclose(a[coluna].astype(float), b[coluna].astype(float), rtol=1e-9)


# --- etapa 3: serviços de ruptura e estoque parado ---
def test_rupturas_so_de_skus_ativos_e_com_totais(entradas):
    from app.servicos import rupturas
    r = rupturas.calcular_de_tabelas(*entradas)
    descontinuados = set(entradas[0]["skus"].query("status == 'descontinuado'")["sku"])
    assert not (set(r["por_sku"]["sku"]) & descontinuados)
    assert not (set(r["dias"]["sku"]) & descontinuados)
    assert r["totais"]["historico"]["dias_ruptura"] == int(r["por_sku"]["dias_ruptura"].sum()) > 0
    assert r["totais"]["ultimos_90_dias"]["dias_ruptura"] <= r["totais"]["historico"]["dias_ruptura"]
    assert r["totais"]["estimativa"]


def test_estoque_parado_do_exemplo_cobre_os_tres_motivos(entradas):
    from app.servicos import estoque_parado
    r = estoque_parado.calcular_de_tabelas(*entradas)
    motivos = {m: x["skus"] for m, x in r["totais"]["por_motivo"].items()}
    assert all(n >= 1 for n in motivos.values())
    assert (r["detalhe"]["acao_status"] == "pendente").all()
    parados = r["detalhe"][r["detalhe"]["situacao"] == "parado"]
    assert parados["motivo"].notna().all() and parados["acao_sugerida"].notna().all()


def test_ver_totais_roda_com_o_exemplo(entradas, capsys):
    from scripts import ver_totais
    assert ver_totais.mostrar_totais(*entradas) == 0
    saida = capsys.readouterr().out
    assert "RUPTURA E VENDA PERDIDA" in saida and "ESTOQUE PARADO" in saida and "SUBESTIMADO" in saida
    assert ver_totais.mostrar_sku("SKU-024", *entradas) == 0   # ruptura
    assert ver_totais.mostrar_sku("SKU-027", *entradas) == 0   # descontinuado parado
    assert ver_totais.mostrar_sku("SKU-001", *entradas) == 0   # saudável
    assert ver_totais.mostrar_sku("NAO-EXISTE", *entradas) == 1


def test_estoque_parado_do_banco_guarda_o_status_da_acao(sessao, escopo, entradas):
    from app.repositorios import acoes_repo
    from app.servicos import estoque_parado
    conteudos = {p.name: p.read_bytes() for p in PASTA_PADRAO.glob("*.csv")}
    carga_dados.carregar(conteudos, sessao, escopo.conjunto_id)
    parametros_servico.salvar(sessao, escopo.espaco_id, entradas[1])
    acoes_repo.salvar_acao(sessao, escopo.espaco_id, "SKU-027", "decidido", "liquidar em lote")
    sessao.commit()
    detalhe = estoque_parado.calcular(sessao, escopo)["detalhe"].set_index("sku")
    assert detalhe.loc["SKU-027", "acao_status"] == "decidido"
    assert detalhe.loc["SKU-027", "acao_observacao"] == "liquidar em lote"
    assert detalhe.loc["SKU-026", "acao_status"] == "pendente"


def test_sem_dados_os_servicos_novos_levantam_o_mesmo_erro(sessao, escopo):
    from app.servicos import estoque_parado, rupturas
    for servico in (rupturas, estoque_parado):
        with pytest.raises(DadosNaoCarregados):
            servico.calcular(sessao, escopo)


# --- etapa 4: compras em 90 dias ---
def test_compras_do_exemplo_tem_fatores_totais_e_so_skus_ativos(entradas):
    from app.servicos import compras
    r = compras.calcular_de_tabelas(*entradas)
    descontinuados = set(entradas[0]["skus"].query("status == 'descontinuado'")["sku"])
    assert not (set(r["sugestoes"]["sku"]) & descontinuados)
    assert r["descontinuados_ignorados"] == len(descontinuados)
    assert [f["nome"] for f in r["fatores_campanha"]] == ["Liquida Inverno", "Black Friday"]
    assert all(1.0 <= f["fator"] < 3 and f["skus_na_conta"] > 0 for f in r["fatores_campanha"])
    t = r["totais"]
    assert abs(t["dentro_do_orcamento"] + t["fora_do_orcamento"] - t["necessidade_total"]) < 1e-6
    assert t["dentro_do_orcamento"] <= t["orcamento"] and abs(t["saldo"] - (t["orcamento"] - t["dentro_do_orcamento"])) < 1e-6
    assert t["skus_todas_aprovadas"] + t["skus_parte_aprovada"] + t["skus_nenhuma_aprovada"] == t["skus_com_sugestao"]
    assert sum(x["necessidade"] for x in t["por_fornecedor"].values()) == pytest.approx(t["necessidade_total"])
    assert sum(x["necessidade"] for x in t["por_classe"].values()) == pytest.approx(t["necessidade_total"])
    assert sum(x["necessidade"] for x in t["por_mes"].values()) == pytest.approx(t["necessidade_total"])


def test_compras_do_exemplo_pedidos_em_dias_do_periodo_e_multiplos_do_lote(entradas):
    from app.servicos import compras
    r = compras.calcular_de_tabelas(*entradas)
    s, skus = r["sugestoes"], entradas[0]["skus"].set_index("sku")
    primeiro, ultimo = r["data_referencia"] + pd.Timedelta(days=1), r["data_referencia"] + pd.Timedelta(days=90)
    assert s["data_pedido"].between(primeiro, ultimo).all()
    assert (s["chegada_prevista"] > s["data_pedido"]).all()
    lote = s["sku"].map(lambda k: skus.loc[k, "moq"] * (12 if skus.loc[k, "unidade_compra"] == "cx 12 un" else 1))
    assert (s["quantidade_unidades"] % lote == 0).all()
    assert (s["unidades_protegidas"] >= 0).all() and (s["unidades_protegidas"] <= s["quantidade_unidades"]).all()


def test_ver_compras_roda_com_o_exemplo(entradas, capsys):
    from scripts import ver_compras
    assert ver_compras.mostrar_totais(*entradas) == 0
    saida = capsys.readouterr().out
    assert "CAMPANHAS" in saida and "ORÇAMENTO" in saida and "todas as sugestões serão compradas" in saida
    assert ver_compras.mostrar_sku("SKU-018", *entradas) == 0     # compra em caixa
    assert "Sugestão 1" in capsys.readouterr().out
    assert ver_compras.mostrar_sku("SKU-027", *entradas) == 0     # descontinuado
    assert ver_compras.mostrar_sku("NAO-EXISTE", *entradas) == 1


def test_compras_do_banco_igual_ao_dos_arquivos(sessao, escopo, entradas):
    from app.servicos import compras
    conteudos = {p.name: p.read_bytes() for p in PASTA_PADRAO.glob("*.csv")}
    carga_dados.carregar(conteudos, sessao, escopo.conjunto_id)
    parametros_servico.salvar(sessao, escopo.espaco_id, entradas[1])
    do_banco = compras.calcular(sessao, escopo)["totais"]
    dos_arquivos = compras.calcular_de_tabelas(*entradas)["totais"]
    for chave in ("necessidade_total", "dentro_do_orcamento", "sugestoes", "margem_protegida"):
        assert do_banco[chave] == pytest.approx(dos_arquivos[chave])


# --- etapa 5: simulador ---
def test_simulador_do_exemplo_tem_os_cenarios_ordenados_e_referencia_zerada(entradas):
    from app.servicos import simulador
    r = simulador.simular_de_tabelas(*entradas)
    ids = [c["id"] for c in r["cenarios"]]
    assert set(ids) == {"uniforme_0.9", "uniforme_0.95", "uniforme_0.98", "uniforme_0.99", "por_classe"}
    capitais = [c["total"]["capital"] for c in r["cenarios"]]
    assert capitais == sorted(capitais)
    ref = next(c for c in r["cenarios"] if c["id"] == r["referencia"])["total"]
    assert ref["margem_protegida"] == 0 and ref["custo_extra"] == 0 and ref["ganho_liquido"] == 0
    uniformes = [c["total"] for c in sorted((c for c in r["cenarios"] if c["id"].startswith("uniforme")),
                                            key=lambda c: c["id"])]
    assert all(a["capital"] < b["capital"] and a["margem_perdida_ano"] > b["margem_perdida_ano"]
               for a, b in zip(uniformes, uniformes[1:]))
    assert "estimativa" in r["frase"] and "não some" in r["avisos"][0]
    for c in r["cenarios"]:
        assert c["total"]["capital"] == pytest.approx(sum(x["capital"] for x in c["por_classe"].values()))


def test_simulador_usa_os_mesmos_skus_da_etapa_4_e_o_nivel_por_classe_reproduz_as_etapas_2_e_4(entradas):
    from app.servicos import compras, parametros_estoque, simulador
    r = simulador.simular_de_tabelas(*entradas)
    c4 = compras.calcular_de_tabelas(*entradas)
    assert r["skus_avaliados"] == c4["skus_avaliados"]
    por_classe = next(c for c in r["cenarios"] if c["id"] == "por_classe")
    assert por_classe["compras_90_dias"]["necessidade_total"] == pytest.approx(c4["totais"]["necessidade_total"])
    assert por_classe["compras_90_dias"]["dentro_do_orcamento"] == pytest.approx(c4["totais"]["dentro_do_orcamento"])
    etapa2, _ = parametros_estoque.calcular_de_tabelas(*entradas)
    es2 = etapa2.set_index("sku")["estoque_seguranca"]
    sim = r["por_sku"]["por_classe"].set_index("sku")
    assert sim["estoque_seguranca"].to_dict() == pytest.approx(es2[sim.index].to_dict())


def test_simulador_nivel_extra_entra_como_cenario_e_nivel_baixo_fica_negativo(entradas):
    from app.servicos import simulador
    r = simulador.simular_de_tabelas(*entradas, nivel_extra=0.80)
    extra = next(c for c in r["cenarios"] if c["id"] == "uniforme_0.8")
    assert extra["total"]["margem_protegida"] < 0 and extra["total"]["custo_extra"] < 0
    assert extra["total"]["ganho_liquido"] == pytest.approx(extra["total"]["margem_protegida"] - extra["total"]["custo_extra"])
    assert r["cenarios"][0]["id"] == "uniforme_0.8"  # menor capital vem primeiro
    repetido = simulador.simular_de_tabelas(*entradas, nivel_extra=0.95)
    assert len(repetido["cenarios"]) == 5 and any("já é um dos cenários padrão" in a for a in repetido["avisos"])


def test_simulador_recusa_nivel_fora_de_50_a_99_9(entradas):
    from app.calculo.simulador import NivelDeServicoInvalido
    from app.servicos import simulador
    for nivel in (0.49, 0.9995, 1.0):
        with pytest.raises(NivelDeServicoInvalido):
            simulador.simular_de_tabelas(*entradas, nivel_extra=nivel)


def test_simulador_nao_grava_nada_no_banco(sessao, escopo, entradas):
    from app.servicos import simulador
    from app.repositorios import dados_repo
    conteudos = {p.name: p.read_bytes() for p in PASTA_PADRAO.glob("*.csv")}
    carga_dados.carregar(conteudos, sessao, escopo.conjunto_id)
    parametros_servico.salvar(sessao, escopo.espaco_id, entradas[1])
    antes = (dados_repo.contar_skus(sessao, escopo.conjunto_id), parametros_servico.obter(sessao, escopo.espaco_id))
    simulador.simular(sessao, escopo, nivel_extra=0.97)
    assert (dados_repo.contar_skus(sessao, escopo.conjunto_id), parametros_servico.obter(sessao, escopo.espaco_id)) == antes


def test_ver_simulador_aceita_nivel_com_virgula_ou_ponto_e_mostra_sku(entradas, capsys):
    from scripts import ver_simulador
    assert ver_simulador.ler_nivel("97,5") == 0.975 and ver_simulador.ler_nivel("97.5") == 0.975
    assert ver_simulador.ler_nivel("97,5%") == 0.975 and ver_simulador.ler_nivel("0,975") == 0.975
    assert ver_simulador.mostrar(*entradas, nivel_extra=0.975) == 0
    saida = capsys.readouterr().out
    assert "97,5% para todos" in saida and "não some uma com a outra" in saida and "COMPRAS DE 90 DIAS" in saida
    assert ver_simulador.mostrar_sku("SKU-018", *entradas) == 0
    assert "falta por ciclo" in capsys.readouterr().out
    assert ver_simulador.mostrar_sku("SKU-027", *entradas) == 1   # descontinuado
    assert "descontinuado" in capsys.readouterr().out
