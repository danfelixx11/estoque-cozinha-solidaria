"""Dados fictícios de demonstração (nenhum dado real da cozinha ou das famílias)."""
from datetime import date, timedelta

import click
from werkzeug.security import generate_password_hash

from . import db
from .models import ItemEstoque, Usuario


def popular_dados_ficticios(hoje: date | None = None) -> None:
    hoje = hoje or date.today()
    db.session.add(
        Usuario(login="voluntario", nome="Voluntário de Teste", senha_hash=generate_password_hash("cozinha123"))
    )
    db.session.add_all(
        [
            ItemEstoque(nome="Arroz 5kg", saldo=6, estoque_minimo=3, validade=hoje + timedelta(days=180)),
            ItemEstoque(nome="Feijão carioca 1kg", saldo=2, estoque_minimo=5, validade=hoje + timedelta(days=120)),
            ItemEstoque(nome="Leite integral 1L", saldo=12, estoque_minimo=6, validade=hoje + timedelta(days=4)),
            ItemEstoque(nome="Óleo de soja 900ml", saldo=8, estoque_minimo=4, validade=hoje + timedelta(days=200)),
            ItemEstoque(nome="Macarrão 500g", saldo=15, estoque_minimo=6, validade=hoje + timedelta(days=150)),
            ItemEstoque(nome="Açúcar 1kg", saldo=7, estoque_minimo=3, validade=hoje + timedelta(days=300)),
        ]
    )
    db.session.commit()


def popular_se_vazio() -> bool:
    """Popula os dados fictícios só quando não há nenhum usuário cadastrado."""
    if db.session.query(Usuario).first() is not None:
        return False
    popular_dados_ficticios()
    return True


def registrar_comandos(app) -> None:
    @app.cli.command("seed")
    def seed():
        """Recria o banco com dados fictícios de demonstração."""
        db.drop_all()
        db.create_all()
        popular_dados_ficticios()
        click.echo("Banco criado com dados fictícios. Usuário: voluntario / cozinha123")
