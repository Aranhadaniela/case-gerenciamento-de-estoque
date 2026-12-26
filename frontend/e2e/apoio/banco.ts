// Mexe direto no banco de TESTE, para montar o que a API já não deixa gravar.
import { execFileSync } from 'node:child_process'
import { PASTA_BACKEND, PYTHON } from './python'

// ler_url_de_teste: a mesma origem que a API de teste usa. Nunca mostra o endereço.
const SCRIPT = `
import sys
from sqlalchemy import create_engine, text
from scripts.api_teste import ler_url_de_teste
try:
    with create_engine(ler_url_de_teste()).begin() as c:
        if not c.execute(text("select current_database()")).scalar_one().endswith("_teste"):
            sys.exit("o banco nao termina em _teste")
        print(c.execute(text("update parametros set periodo_revisao_dias = :novo where periodo_revisao_dias = :marca"),
                        {"marca": int(sys.argv[1]), "novo": int(sys.argv[2])}).rowcount)
except Exception as e:
    sys.exit(type(e).__name__)
`

/** Troca o período de revisão de quem gravou \`marca\`. Devolve quantas linhas mudaram. */
export function gravarPeriodoDeRevisao(marca: number, novo: number): number {
  const saida = execFileSync(PYTHON, ['-c', SCRIPT, String(marca), String(novo)], {
    cwd: PASTA_BACKEND,
    encoding: 'utf8',
  })
  return Number(saida.trim())
}
