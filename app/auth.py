"""Autenticação, sessão e proteção CSRF (RNF01 / RNF02)."""
import functools
import hmac
import secrets

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for
from sqlalchemy import select
from werkzeug.security import check_password_hash

from . import db
from .models import Usuario

bp = Blueprint("auth", __name__)


def gerar_token_csrf() -> str:
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


@bp.app_context_processor
def injetar_csrf():
    return {"csrf_token": gerar_token_csrf}


@bp.before_app_request
def carregar_usuario_e_validar_csrf():
    usuario_id = session.get("usuario_id")
    g.usuario = db.session.get(Usuario, usuario_id) if usuario_id else None

    if request.method == "POST":
        enviado = request.form.get("csrf_token", "")
        esperado = session.get("csrf_token", "")
        if not esperado or not hmac.compare_digest(enviado, esperado):
            abort(400)


def login_obrigatorio(view):
    @functools.wraps(view)
    def envolvida(**kwargs):
        if g.usuario is None:
            return redirect(url_for("auth.login", proximo=request.path))
        return view(**kwargs)

    return envolvida


@bp.route("/login", methods=["GET", "POST"])
def login():
    erro = None
    if request.method == "POST":
        login_informado = request.form.get("login", "").strip()
        senha = request.form.get("senha", "")
        usuario = db.session.scalar(select(Usuario).where(Usuario.login == login_informado))
        if usuario is None or not check_password_hash(usuario.senha_hash, senha):
            # Mensagem única para não revelar se o usuário existe.
            erro = "Usuário ou senha incorretos."
        else:
            session.clear()
            session["usuario_id"] = usuario.id
            proximo = request.args.get("proximo", "")
            if not proximo.startswith("/") or proximo.startswith("//"):
                proximo = url_for("principal.menu")
            return redirect(proximo)
    return render_template("login.html", erro=erro), (401 if erro else 200)


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Você saiu do sistema.", "info")
    return redirect(url_for("auth.login"))
