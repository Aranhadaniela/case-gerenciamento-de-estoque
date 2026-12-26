"""Erros de negócio. As rotas (etapa 6) transformam estes em resposta 409."""

from app.calculo.constantes import DATA_MAXIMA, DATA_MINIMA, MAX_PERIODO_REVISAO_DIAS


class DadosNaoCarregados(Exception):
    def __init__(self):
        super().__init__("Os dados ainda não foram carregados. Envie os CSVs em POST /api/dados primeiro.")


class ParametrosAusentes(Exception):
    def __init__(self):
        super().__init__("Os parâmetros ainda não foram definidos. Grave-os em PUT /api/parametros primeiro.")


class SkuNaoEncontrado(Exception):
    def __init__(self, sku: str):
        self.sku = sku
        super().__init__("SKU não encontrado no cadastro.")


class ErroDeEntrada(Exception):
    """Entrada inválida que o Pydantic não pega (por exemplo, nível do simulador)."""


class LimiteDeEspacos(Exception):
    def __init__(self):
        super().__init__("O app está no limite de visitantes com dados carregados ao mesmo tempo. Tente de novo "
                         "mais tarde.")


class DadosJaCarregados(Exception):
    def __init__(self):
        super().__init__("Este espaço já tem dados. Nada foi trocado.")


class EnvioEmAndamento(Exception):
    def __init__(self):
        super().__init__("Há um envio de dados em andamento neste espaço. Espere ele terminar.")


class EspacoApagado(Exception):
    def __init__(self):
        super().__init__("Este espaço foi apagado enquanto o pedido era atendido. Tente de novo.")


class ParametrosForaDosLimites(Exception):
    def __init__(self):
        super().__init__(
            "Um parâmetro gravado antes dos limites atuais impede o cálculo. Abra Parâmetros, corrija e salve: "
            f"período de revisão até {MAX_PERIODO_REVISAO_DIAS} dias e campanhas entre "
            f"{DATA_MINIMA:%d/%m/%Y} e {DATA_MAXIMA:%d/%m/%Y}.")
