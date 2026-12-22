"""Carrega uma pasta com os 5 CSVs (e, se existir, parametros.json) no banco principal.

Uso (dentro de backend/):  python -m scripts.carregar_dados CAMINHO_DA_PASTA [--sim]

--sim pula a pergunta de confirmação. A tela mostra só quantidades e alertas,
nunca valores dos dados.
"""
import sys
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.banco import criar_fabrica_sessoes, criar_motor, criar_tabelas
from app.config import obter_configuracoes
from app.dados.leitor import ARQUIVOS
from app.servicos import carga_dados, parametros_servico

LIMITE_ERROS_POR_ARQUIVO = 20


def _perguntar(texto: str) -> bool:
    return input(f"{texto} [s/N] ").strip().lower() in ("s", "sim")


def executar(pasta: Path, sessao: Session, confirmar=_perguntar, avisos_extras: str = "") -> bool:
    """Devolve True se carregou. `confirmar` é uma função (texto -> bool), trocável nos testes."""
    conteudos = {arq: (pasta / arq).read_bytes() for arq, _ in ARQUIVOS.values() if (pasta / arq).exists()}
    arquivo_param = pasta / "parametros.json"
    parametros = None
    if arquivo_param.exists():
        try:
            parametros = parametros_servico.parametros_de_json(arquivo_param.read_bytes())
        except ValidationError as e:
            print("parametros.json inválido:")
            for erro in e.errors():
                print(f"  - {'.'.join(str(p) for p in erro['loc'])}: {erro['msg']}")
            return False

    # Valida tudo ANTES de pedir confirmação ou tocar no banco.
    _, erros, alertas = carga_dados.processar(conteudos)
    if erros:
        print(f"{len(erros)} erro(s) bloqueiam a carga. Nada foi alterado no banco.")
        for arquivo in sorted({e.arquivo for e in erros}):
            do_arquivo = [e for e in erros if e.arquivo == arquivo]
            print(f"  {arquivo}: {len(do_arquivo)} erro(s)")
            for e in do_arquivo[:LIMITE_ERROS_POR_ARQUIVO]:
                print(f"    linha {e.linha if e.linha else '-'}: {e.motivo}")
            if len(do_arquivo) > LIMITE_ERROS_POR_ARQUIVO:
                print(f"    ... e mais {len(do_arquivo) - LIMITE_ERROS_POR_ARQUIVO}")
        return False

    situacao = carga_dados.situacao_do_banco(sessao)
    aviso = avisos_extras
    if any(situacao.values()):
        aviso = "O banco já tem dados. Eles serão SUBSTITUÍDOS. " + aviso
    if parametros is not None:
        aviso += "Os parâmetros e as campanhas atuais serão SUBSTITUÍDOS pelos do parametros.json. "
    if aviso:
        print("ATENÇÃO: " + aviso.strip())
    if aviso and not confirmar("Continuar?"):
        print("Cancelado. Nada foi alterado.")
        return False

    resultado = carga_dados.carregar(conteudos, sessao)
    if parametros is not None:
        parametros_servico.salvar(sessao, parametros)

    print("Carga concluída. Linhas gravadas:")
    for tabela, qtd in resultado.linhas_gravadas.items():
        print(f"  {tabela}: {qtd}")
    print("Parâmetros: " + ("gravados" if parametros is not None else "mantidos como estavam"))
    print(f"Alertas ({len(resultado.alertas)}):")
    for a in resultado.alertas:
        print(f"  - {a.quantidade} {a.descricao}")
    return True


def principal(argv: list[str], avisos_extras: str = "") -> int:
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        return 2
    pasta = Path(args[0])
    if not pasta.is_dir():
        print("A pasta informada não existe.")
        return 2
    motor = criar_motor(obter_configuracoes().database_url)
    criar_tabelas(motor)
    confirmar = (lambda _texto: True) if "--sim" in argv else _perguntar
    with criar_fabrica_sessoes(motor)() as sessao:
        return 0 if executar(pasta, sessao, confirmar, avisos_extras) else 1


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
