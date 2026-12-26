# Segurança e publicação

[Voltar ao README](../README.md)

**Não há login, por escolha de escopo:** o app abre direto. O que separa os visitantes é o [cookie do espaço](arquitetura.md#um-espaço-por-visitante):
um não vê nem muda os dados do outro, mas quem tiver o cookie de alguém entra no espaço dessa pessoa. Em desenvolvimento
(`app.servidor`), a API sobe sempre em `127.0.0.1`; só a entrada do container (`app.producao`) aceita pedidos de fora.

**Para usar com dados reais em uma empresa, seria preciso acrescentar controle de acesso.**

O que a API faz hoje:

- **Origem:** em `POST`, `PUT` e `DELETE`, um cabeçalho `Origin` diferente do frontend e da própria API recebe `403`. Pedidos sem
  esse cabeçalho (terminal, `curl`) passam. O CORS aceita só `FRONTEND_URL`, sem credenciais.
- **Cookie:** `HttpOnly`, `SameSite=Lax`, `Secure` (`COOKIE_SECURE`), sem dados pessoais. O banco guarda só o SHA-256 do código.
- **Agente de IA:** é a única parte que envia algo para fora da máquina (ver [o que sai](agente.md#o-que-é-enviado-ao-modelo)).
- **Envio de arquivos:** cada CSV tem tamanho máximo (`MAX_UPLOAD_MB`).
- **Erros:** todos no mesmo formato; o `500` devolve só uma mensagem genérica, e o detalhe fica no log do servidor.

## Publicar (Railway)

O [`Dockerfile`](../Dockerfile) monta uma imagem só: a API serve as telas e `/api` no mesmo endereço. O HTTPS é do Railway.

1. No mesmo projeto do app, crie o PostgreSQL.
2. No serviço do app, gere o domínio público (porta `8000`).
3. Crie as variáveis: `DATABASE_URL` (**segredo**; use a referência à URL interna do PostgreSQL), `FRONTEND_URL` (o
   domínio, com `https://`), `COOKIE_SECURE=true` e `PORT=8000`. Para o agente, `IA_BASE_URL`, `IA_MODELO`, `IA_CHAVE`
   (**segredo**) e `IA_PERMITIR_DADOS_PROPRIOS`. Os limites são opcionais.
4. Defina o healthcheck como `/api/saude` e mantenha **uma instância só**.

Os cálculos pesados rodam **um por vez** (`app/fila.py`), para a memória não somar; quem chega junto espera. A fila vale
dentro de um processo: com mais instâncias ou processos, ela não vale entre eles. O app foi medido com 1 GB.

## O que ainda falta

- **Controle de acesso e limite de pedidos:** sem eles, qualquer pessoa com o endereço envia dados e, com a IA liberada,
  gasta a cota.
- **Backup do banco** e plano de restauração.
- **Migração de tabelas:** se elas mudarem, o banco precisa ser recriado.
