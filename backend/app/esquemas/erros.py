"""Modelos de saída da carga: erros que bloqueiam e alertas de correção automática."""
from pydantic import BaseModel


class ErroDados(BaseModel):
    arquivo: str
    linha: int | None  # linha do arquivo (1 = cabeçalho); None = erro do arquivo todo
    campo: str | None = None  # coluna com problema; None = erro do arquivo todo
    motivo: str  # nunca repete o valor do dado, só descreve o problema
    como_corrigir: str = ""


class AlertaDados(BaseModel):
    tipo: str
    descricao: str
    quantidade: int


class ResultadoCarga(BaseModel):
    ok: bool
    erros: list[ErroDados]
    alertas: list[AlertaDados]
    linhas_gravadas: dict[str, int]
    arquivos: list[dict] = []  # situação por arquivo (ok, com_erro, nao_conferido)
    registro: dict | None = None  # a carga gravada: carregada_em, arquivos, ajustes
