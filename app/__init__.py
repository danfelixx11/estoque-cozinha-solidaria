"""Fábrica da aplicação Flask do MVP Controle de Estoque e Entregas."""
import os

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)

    database_url = os.environ.get("DATABASE_URL", "sqlite:///estoque.db")
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)

    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-somente-local"),
        SQLALCHEMY_DATABASE_URI=database_url,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        DIAS_ALERTA_VALIDADE=7,
    )
    if config:
        app.config.update(config)

    os.makedirs(app.instance_path, exist_ok=True)
    db.init_app(app)

    from . import auth, routes, seed

    app.register_blueprint(auth.bp)
    app.register_blueprint(routes.bp)
    seed.registrar_comandos(app)

    @app.errorhandler(404)
    def nao_encontrado(_erro):
        from flask import render_template

        return render_template("erro.html", mensagem="Página não encontrada."), 404

    @app.errorhandler(500)
    def erro_interno(_erro):
        from flask import render_template

        # Mensagem genérica: não expõe detalhes técnicos do sistema ou do banco (RNF02).
        return render_template("erro.html", mensagem="Algo deu errado. Tente novamente."), 500

    return app
