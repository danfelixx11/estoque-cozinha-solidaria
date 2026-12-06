"""Testes do que o deploy e o monitoramento usam: /saude e inicialização do banco."""
from app import create_app, db
from app.models import ItemEstoque, Usuario
from app.seed import popular_se_vazio


def test_saude_responde_ok_sem_login(client):
    resposta = client.get("/saude")
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["status"] == "ok" and dados["banco"] == "ok"


def test_saude_retorna_503_quando_banco_falha(app, client, monkeypatch):
    def falhar(*_args, **_kwargs):
        raise RuntimeError("banco fora do ar")

    monkeypatch.setattr(db.session, "execute", falhar)
    resposta = client.get("/saude")
    assert resposta.status_code == 503
    assert resposta.get_json()["banco"] == "indisponivel"
    assert "fora do ar" not in resposta.get_data(as_text=True)


def test_popular_se_vazio_nao_duplica_dados(app):
    assert popular_se_vazio() is False
    assert db.session.query(Usuario).count() == 1


def test_inicializar_banco_cria_tabelas_e_dados(tmp_path, monkeypatch):
    monkeypatch.setenv("INICIALIZAR_BANCO", "1")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'deploy.db'}")
    app = create_app()
    with app.app_context():
        assert db.session.query(ItemEstoque).count() == 6
        db.engine.dispose()
    # Segunda inicialização (novo deploy) não apaga nem duplica.
    app2 = create_app()
    with app2.app_context():
        assert db.session.query(ItemEstoque).count() == 6
        db.engine.dispose()
