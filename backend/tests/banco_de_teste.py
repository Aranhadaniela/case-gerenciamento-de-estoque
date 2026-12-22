"""Deixa o estoque_teste pronto depressa: esvazia em vez de recriar as tabelas e guarda uma cópia de um
cenário demorado de montar (dados enviados, rodada do agente) para restaurar a cada teste."""
from sqlalchemy import Engine, text

from app import modelos  # noqa: F401  (registra as tabelas)
from app.banco import Base, criar_tabelas


def limpar_banco(motor: Engine) -> None:
    """Tabelas no formato atual, vazias e com a numeração do começo."""
    try:
        criar_tabelas(motor)
    except RuntimeError:  # algum teste deixou tabelas de outro formato
        Base.metadata.drop_all(motor)
        Base.metadata.create_all(motor)
    with motor.begin() as c:
        nomes = ", ".join(t.name for t in Base.metadata.sorted_tables)
        c.execute(text(f"TRUNCATE {nomes} RESTART IDENTITY CASCADE"))


def guardar(motor: Engine, foto: str) -> None:
    with motor.begin() as c:
        c.execute(text(f"DROP SCHEMA IF EXISTS {foto} CASCADE"))
        c.execute(text(f"CREATE SCHEMA {foto}"))
        for t in Base.metadata.sorted_tables:
            c.execute(text(f"CREATE TABLE {foto}.{t.name} AS TABLE public.{t.name}"))


def restaurar(motor: Engine, foto: str) -> None:
    limpar_banco(motor)
    with motor.begin() as c:
        for t in Base.metadata.sorted_tables:  # na ordem das chaves estrangeiras
            c.execute(text(f"INSERT INTO public.{t.name} SELECT * FROM {foto}.{t.name}"))
            if "id" in t.c:
                c.execute(text(f"SELECT setval(pg_get_serial_sequence('{t.name}', 'id'), "
                               f"coalesce(max(id), 0) + 1, false) FROM public.{t.name}"))


def apagar_foto(motor: Engine, foto: str) -> None:
    with motor.begin() as c:
        c.execute(text(f"DROP SCHEMA IF EXISTS {foto} CASCADE"))
