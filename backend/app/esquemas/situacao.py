"""Situação do sistema e carga de dados."""
from datetime import date
from typing import Literal

from app.esquemas.base import Aviso, DataHora, Esquema


class ArquivoCarga(Esquema):
    arquivo: str
    linhas_lidas: int
    linhas_gravadas: int


class AjusteCarga(Esquema):
    tipo: str
    quantidade: int
    explicacao: str


class UltimaCarga(Esquema):
    carregada_em: DataHora
    arquivos: list[ArquivoCarga]
    ajustes: list[AjusteCarga]


class Espaco(Esquema):
    expira_em: DataHora | None  # null = este visitante não tem espaço
    expirado: bool  # o cookie era de um espaço que não existe mais


class AgenteNaSituacao(Esquema):
    configurado: bool  # há modelo e chave de IA
    liberado: bool  # quem publicou o app permite enviar dados à IA


class Situacao(Esquema):
    tem_dados: bool
    tem_parametros: bool
    data_referencia: date | None
    skus: int
    ultima_carga: UltimaCarga | None
    demonstracao: bool  # os dados em uso são os fictícios
    parametros_de_exemplo: bool  # dados próprios, com os parâmetros ainda da demonstração
    espaco: Espaco
    agente: AgenteNaSituacao


class ErroArquivo(Esquema):
    linha: int | None  # conta o cabeçalho; None = erro do arquivo todo
    campo: str | None
    motivo: str
    como_corrigir: str


class ArquivoComErros(Esquema):
    arquivo: str
    situacao: Literal["ok", "com_erro", "nao_conferido"]
    quantidade_erros: int
    erros_omitidos: int  # erros que existem mas não vieram na lista (limite por arquivo)
    erros: list[ErroArquivo]
