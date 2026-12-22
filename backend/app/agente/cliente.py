"""Chamada ao modelo no formato /chat/completions da OpenAI, com httpx. Uma chamada = uma tentativa;
quem decide repetir é o ciclo (app/agente/execucao.py), porque cada tentativa conta no limite.

Nada daqui registra a chave nem o corpo das respostas."""
import httpx

from app.agente.erros import IaIndisponivel, IaLimiteAtingido, IaNaoConfigurada

TEMPO_LIMITE_S = 60
STATUS_TEMPORARIOS = {408, 500, 502, 503, 504}


class FalhaTemporaria(IaIndisponivel):
    """Vale uma nova tentativa."""


class ClienteIA:
    def __init__(self, base_url: str, modelo: str | None, chave: str | None,
                 transporte: httpx.BaseTransport | None = None, tempo_limite: float = TEMPO_LIMITE_S):
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.modelo = modelo
        self._chave = chave
        self._transporte = transporte
        self._tempo_limite = tempo_limite

    @classmethod
    def da_configuracao(cls, cfg) -> "ClienteIA":
        padrao = type(cfg).model_fields["ia_base_url"].default
        chave = cfg.ia_chave.get_secret_value() if cfg.ia_chave else None
        return cls(cfg.ia_base_url or padrao, cfg.ia_modelo, chave)

    @property
    def configurado(self) -> bool:
        return bool(self.modelo and self._chave)

    def verificar(self) -> None:
        if not self.configurado:
            raise IaNaoConfigurada()

    def completar(self, mensagens: list[dict], ferramentas: list[dict]) -> dict:
        """Devolve a mensagem do modelo exatamente como veio (inclusive campos desconhecidos)."""
        self.verificar()
        try:
            with httpx.Client(transport=self._transporte, timeout=self._tempo_limite) as http:
                r = http.post(self.url, headers={"Authorization": f"Bearer {self._chave}"},
                              json={"model": self.modelo, "messages": mensagens, "tools": ferramentas})
        except httpx.TransportError:  # tempo esgotado, conexão recusada etc.
            raise FalhaTemporaria() from None
        except (httpx.HTTPError, httpx.InvalidURL, ValueError):  # ValueError: chave com caractere inválido
            raise IaIndisponivel("Não foi possível chamar a IA. Confira IA_BASE_URL e IA_CHAVE.") from None
        if r.status_code == 429:
            raise IaLimiteAtingido()
        if r.status_code in STATUS_TEMPORARIOS:
            raise FalhaTemporaria()
        if r.status_code != 200:
            raise IaIndisponivel(f"A IA recusou o pedido (HTTP {r.status_code}). Confira IA_BASE_URL, "
                                 "IA_MODELO e IA_CHAVE.")
        try:
            mensagem = r.json()["choices"][0]["message"]
            chamadas = mensagem.get("tool_calls") or []
            if not all(isinstance(c["function"]["name"], str) for c in chamadas):
                raise TypeError("nome de ferramenta inválido")
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise IaIndisponivel("A IA devolveu uma resposta que não dá para ler.") from None
        return mensagem
