"""Conexão com o PostgreSQL. Só cria o motor, as sessões e as tabelas."""
from sqlalchemy import Engine, create_engine, func, inspect, select
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Classe-mãe de todas as tabelas (ver app/modelos)."""


def criar_motor(url: str | None) -> Engine:
    if not url:
        raise RuntimeError("DATABASE_URL não definida. Copie .env.example para .env e preencha.")
    # hide_parameters: valores de dados não aparecem nas mensagens de erro do SQL (nem no log).
    return create_engine(url, pool_pre_ping=True, hide_parameters=True)


def criar_fabrica_sessoes(motor: Engine) -> sessionmaker[Session]:
    # expire_on_commit=False: objetos continuam legíveis depois do commit.
    return sessionmaker(motor, expire_on_commit=False)


# Travas de transação (pg_advisory_xact_lock): soltam sozinhas no commit ou rollback, o que funciona
# também com um pool de conexões na frente do banco.
TRAVA_TABELAS, TRAVA_VAGAS, TRAVA_USO_IA = 730_001, 730_002, 730_003


def travar_transacao(conexao, chave: int) -> None:
    """Espera a vez. `conexao` pode ser uma Session ou uma Connection."""
    conexao.execute(select(func.pg_advisory_xact_lock(chave)))


def criar_tabelas(motor: Engine) -> None:
    """Cria o que falta. Recusa um banco no formato antigo (create_all não altera tabelas)."""
    from app import modelos  # noqa: F401  (importar registra as tabelas na Base)

    with motor.begin() as conexao:
        travar_transacao(conexao, TRAVA_TABELAS)
        inspetor = inspect(conexao)
        for tabela in Base.metadata.sorted_tables:
            if not inspetor.has_table(tabela.name):
                continue
            # Coluna a mais, a menos ou que passou a aceitar vazio: create_all não resolve nenhuma.
            no_banco = {c["name"]: c["nullable"] for c in inspetor.get_columns(tabela.name)}
            if no_banco != {c.name: c.nullable for c in tabela.columns}:
                raise RuntimeError("O banco está no formato antigo. Recrie as tabelas (os dados serão apagados): "
                                   "python -m scripts.recriar_banco")
        Base.metadata.create_all(conexao)
