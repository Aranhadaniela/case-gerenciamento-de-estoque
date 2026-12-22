"""APAGA todas as tabelas do app no banco principal e cria de novo, vazias.

Uso (dentro de backend/):  python -m scripts.recriar_banco

Mostra o nome do banco e só continua se você digitar esse nome. Pare a API antes.
"""
import sys

from sqlalchemy import Engine, text

from app import modelos  # noqa: F401  (registra as tabelas)
from app.banco import Base, criar_motor, criar_tabelas
from app.config import obter_configuracoes

TABELAS_ANTIGAS = ["trava_agente"]  # de versões anteriores


def executar(motor: Engine, perguntar=input) -> bool:
    nome = motor.url.database
    print(f"ATENÇÃO: todas as tabelas do app no banco '{nome}' serão APAGADAS, com tudo o que há nelas.")
    if perguntar("Para confirmar, digite o nome do banco: ").strip() != nome:
        print("Cancelado. Nada foi alterado.")
        return False
    with motor.begin() as conexao:
        aspas = conexao.dialect.identifier_preparer.quote
        for tabela in [t.name for t in Base.metadata.sorted_tables] + TABELAS_ANTIGAS:
            conexao.execute(text(f"DROP TABLE IF EXISTS {aspas(tabela)} CASCADE"))
    criar_tabelas(motor)
    print("Tabelas recriadas, vazias. Cada visitante envia os próprios CSVs pelo app.")
    return True


if __name__ == "__main__":
    sys.exit(0 if executar(criar_motor(obter_configuracoes().database_url)) else 1)
