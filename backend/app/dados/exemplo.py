"""Os dados fictícios prontos: o zip do repositório e os parâmetros de exemplo do README."""
import zipfile
from datetime import date

from app.config import PASTA_BACKEND
from app.dados.leitor import ARQUIVOS
from app.esquemas.parametros import Campanha, NiveisServico, Parametros

NOME_DO_ZIP = "dados_ficticios.zip"
# No container, o Dockerfile copia o zip para exemplo/. No repositório, ele fica em docs/exemplo/.
_LUGARES = (PASTA_BACKEND / "exemplo" / NOME_DO_ZIP, PASTA_BACKEND.parent / "docs" / "exemplo" / NOME_DO_ZIP)

PARAMETROS = Parametros(
    orcamento_90_dias=250000, custo_capital_ano=0.12, custo_armazenagem_mes=0.01, desconto_maximo=0.30,
    nivel_servico=NiveisServico(A=0.98, B=0.95, C=0.90), limite_cobertura_dias=120, periodo_revisao_dias=14,
    campanhas=[Campanha(nome="Liquida Inverno", inicio=date(2026, 8, 10), fim=date(2026, 8, 17)),
               Campanha(nome="Black Friday", inicio=date(2026, 11, 20), fim=date(2026, 11, 30))])


def caminho_do_zip():
    for caminho in _LUGARES:
        if caminho.is_file():
            return caminho
    raise FileNotFoundError(f"{NOME_DO_ZIP} não encontrado")


def ler_csvs() -> dict[str, bytes]:
    """{nome_do_arquivo: bytes}, como o envio espera."""
    with zipfile.ZipFile(caminho_do_zip()) as zip_:
        return {arquivo: zip_.read(arquivo) for arquivo, _ in ARQUIVOS.values()}
