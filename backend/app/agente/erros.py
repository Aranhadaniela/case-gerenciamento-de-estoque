"""Erros do agente. app/erros_api.py transforma cada um na resposta HTTP (`status` e `codigo`)."""


class ErroDoAgente(Exception):
    status = 409
    codigo = "erro_agente"
    mensagem = "Não foi possível concluir."

    def __init__(self, mensagem: str | None = None):
        super().__init__(mensagem or self.mensagem)


class IaNaoConfigurada(ErroDoAgente):
    status, codigo = 503, "ia_nao_configurada"
    mensagem = "A IA não está configurada: defina IA_MODELO e IA_CHAVE no .env."


class IaLimiteAtingido(ErroDoAgente):
    status, codigo = 429, "ia_limite_atingido"
    mensagem = "O provedor da IA informou que o limite de uso foi atingido. Tente mais tarde."


class LimiteDoEspaco(ErroDoAgente):
    status, codigo = 429, "limite_rodadas_espaco"
    mensagem = "Este espaço já usou as rodadas do agente das últimas 24 horas. Tente mais tarde."


class LimiteTotal(ErroDoAgente):
    status, codigo = 429, "limite_rodadas_total"
    mensagem = "O app já usou todas as rodadas do agente das últimas 24 horas. Tente mais tarde."


class IaIndisponivel(ErroDoAgente):
    status, codigo = 502, "ia_indisponivel"
    mensagem = "A IA não respondeu. Tente de novo em alguns minutos."


class DadosPropriosBloqueados(ErroDoAgente):
    codigo = "dados_proprios_bloqueados"
    mensagem = ("O agente está bloqueado: o envio de dados à IA não foi liberado "
                "(IA_PERMITIR_DADOS_PROPRIOS=false).")


class ConfirmacaoNecessaria(ErroDoAgente):
    codigo = "confirmacao_necessaria"
    mensagem = "Confirme o envio dos dados à IA para rodar o agente (confirmo_envio_ia)."


class RodadaEmAndamento(ErroDoAgente):
    codigo = "rodada_em_andamento"
    mensagem = "Há uma rodada do agente em andamento. Espere ela terminar."


class DadosMudaramNaRodada(ErroDoAgente):
    codigo = "dados_mudaram_durante_rodada"
    mensagem = "Os dados ou os parâmetros mudaram durante a rodada. Nada foi gravado; rode de novo."


class RascunhoNaoEncontrado(ErroDoAgente):
    status, codigo = 404, "rascunho_nao_encontrado"
    mensagem = "Rascunho não encontrado."


class RascunhoDesatualizado(ErroDoAgente):
    codigo = "rascunho_desatualizado"
    mensagem = "Os dados ou os parâmetros mudaram desde a rodada. Rode o agente de novo."


class RascunhoIndisponivel(ErroDoAgente):
    codigo = "rascunho_indisponivel"
    mensagem = "Este rascunho foi descartado ou substituído por uma rodada mais nova."


class CompraAnteriorPendente(ErroDoAgente):
    codigo = "compra_anterior_pendente"
    mensagem = "Aprove antes o rascunho que tem a primeira compra deste SKU."


class CompraPosteriorAprovada(ErroDoAgente):
    codigo = "compra_posterior_aprovada"
    mensagem = "Descarte antes o rascunho aprovado que tem a compra seguinte deste SKU."
