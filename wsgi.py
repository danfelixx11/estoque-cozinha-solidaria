"""Ponto de entrada para o servidor de produção (gunicorn wsgi:app)."""
from app import create_app

app = create_app()
