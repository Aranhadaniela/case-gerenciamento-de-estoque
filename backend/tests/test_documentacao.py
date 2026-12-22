"""O Swagger descreve a API como ela responde. Não precisa de banco."""
from app.main import criar_app

ESQUEMA = criar_app().openapi()
ROTAS = {(m.upper(), c): op for c, ops in ESQUEMA["paths"].items() for m, op in ops.items()}


def test_toda_rota_tem_titulo_e_grupo_descrito():
    grupos = {g["name"] for g in ESQUEMA["tags"]}
    for rota, op in ROTAS.items():
        assert op.get("summary"), rota
        assert set(op["tags"]) <= grupos, rota


def test_erros_no_formato_da_api():
    assert "HTTPValidationError" not in str(ESQUEMA)
    for (metodo, caminho), op in ROTAS.items():
        assert not {"401", "429"} & set(op["responses"]), caminho
        assert not op.get("security"), caminho
        if metodo in ("POST", "PUT", "DELETE"):
            assert "403" in op["responses"], caminho
