"""Erros de negócio. As rotas (etapa 6) transformam estes em resposta 409."""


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


class EnvioEmAndamento(Exception):
    def __init__(self):
        super().__init__("Há um envio de dados em andamento neste espaço. Espere ele terminar.")


class EspacoApagado(Exception):
    def __init__(self):
        super().__init__("Este espaço foi apagado enquanto o pedido era atendido. Tente de novo.")
