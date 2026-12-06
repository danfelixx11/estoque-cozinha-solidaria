import os
import re
from datetime import date

import pytest

from app import create_app, db
from app.seed import popular_dados_ficticios


@pytest.fixture
def app():
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "teste",
            "SQLALCHEMY_DATABASE_URI": os.environ.get("TEST_DATABASE_URL", "sqlite:///:memory:"),
        }
    )
    with app.app_context():
        db.drop_all()
        db.create_all()
        popular_dados_ficticios(hoje=date.today())
        yield app
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


def extrair_csrf(html: str) -> str:
    achado = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert achado, "token CSRF não encontrado no formulário"
    return achado.group(1)


@pytest.fixture
def logado(client):
    pagina = client.get("/login").get_data(as_text=True)
    resposta = client.post(
        "/login", data={"login": "voluntario", "senha": "cozinha123", "csrf_token": extrair_csrf(pagina)}
    )
    assert resposta.status_code == 302
    return client
