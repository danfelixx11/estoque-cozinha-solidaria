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
    # O Render entrega "postgresql://" (ou "postgres://"); sem o driver na URL o
    # SQLAlchemy procura o psycopg2, que não está instalado. Força o psycopg 3.
    for prefixo in ("postgres://", "postgresql://"):
        if database_url.startswith(prefixo):
            database_url = database_url.replace(prefixo, "postgresql+psycopg://", 1)
            break

    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-somente-local"),
        SQLALCHEMY_DATABASE_URI=database_url,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        DIAS_ALERTA_VALIDADE=7,
        SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "0") == "1",
        INICIALIZAR_BANCO=os.environ.get("INICIALIZAR_BANCO", "0") == "1",
        # Testa a conexão antes de usar e descarta as que caíram (banco gerenciado
        # pode encerrar conexões ociosas).
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
    )
    if config:
        app.config.update(config)

    os.makedirs(app.instance_path, exist_ok=True)
    db.init_app(app)

    from . import auth, routes, saude, seed

    app.register_blueprint(auth.bp)
    app.register_blueprint(routes.bp)
    app.register_blueprint(saude.bp)
    seed.registrar_comandos(app)

    if app.config["INICIALIZAR_BANCO"]:
        # Em produção (deploy): cria as tabelas e os dados fictícios de demonstração
        # apenas se o banco ainda estiver vazio. Nunca apaga dados existentes.
        with app.app_context():
            db.create_all()
            seed.popular_se_vazio()
            # Com gunicorn --preload este código roda no processo principal, antes
            # de criar os workers. Fecha as conexões abertas aqui para que cada
            # worker abra as suas: conexão compartilhada entre processos quebra o SSL.
            db.engine.dispose()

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
