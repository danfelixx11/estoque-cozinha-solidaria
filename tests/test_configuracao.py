"""Testes da configuração da aplicação e do comando de dados fictícios."""
from app import create_app


def test_converte_url_postgres_do_provedor(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://u:s@host/banco")
    app = create_app({"TESTING": True})
    assert app.config["SQLALCHEMY_DATABASE_URI"].startswith("postgresql+psycopg://")


def test_comando_seed(app):
    resultado = app.test_cli_runner().invoke(args=["seed"])
    assert "dados fictícios" in resultado.output


def test_converte_url_postgresql_do_render(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:s@host/banco")
    app = create_app({"TESTING": True})
    assert app.config["SQLALCHEMY_DATABASE_URI"] == "postgresql+psycopg://u:s@host/banco"


def test_pool_testa_conexao_antes_de_usar():
    app = create_app({"TESTING": True})
    assert app.config["SQLALCHEMY_ENGINE_OPTIONS"]["pool_pre_ping"] is True
