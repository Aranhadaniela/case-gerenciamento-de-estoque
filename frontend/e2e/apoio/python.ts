import { existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

export const PASTA_BACKEND = fileURLToPath(new URL('../../../backend', import.meta.url))

const doVenv = `${PASTA_BACKEND}/.venv/${process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python'}`

/** PYTHON_TESTE manda; sem ela, o .venv do backend ou o Python do sistema. */
export const PYTHON =
  process.env.PYTHON_TESTE ??
  (existsSync(doVenv) ? doVenv : process.platform === 'win32' ? 'python' : 'python3')
