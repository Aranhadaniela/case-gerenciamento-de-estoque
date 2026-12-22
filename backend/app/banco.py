"""Conexão com o PostgreSQL. Só cria o motor, as sessões e as tabelas."""
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Classe-mãe de todas as tabelas (ver app/modelos)."""


def criar_motor(url: str | None) -> Engine:
    if not url:
        raise RuntimeError("DATABASE_URL não definida. Copie .env.example para .env e preencha.")
    return create_engine(url, pool_pre_ping=True)


def criar_fabrica_sessoes(motor: Engine) -> sessionmaker[Session]:
    # expire_on_commit=False: objetos continuam legíveis depois do commit.
    return sessionmaker(motor, expire_on_commit=False)


def criar_tabelas(motor: Engine) -> None:
    from app import modelos  # noqa: F401  (importar registra as tabelas na Base)

    Base.metadata.create_all(motor)
