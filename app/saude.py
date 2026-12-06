"""Endpoint de saúde para o monitoramento pós-lançamento (uptime e health check)."""
from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify
from sqlalchemy import text

from . import db

bp = Blueprint("saude", __name__)


@bp.route("/saude")
def saude():
    """Retorna 200 quando a aplicação e o banco respondem; 503 quando o banco falha.

    Não exige login e não expõe dados do sistema, apenas o estado dos componentes.
    """
    try:
        db.session.execute(text("SELECT 1"))
        banco = "ok"
    except Exception:  # noqa: BLE001 - qualquer falha de banco deve virar 503
        # Detalhe só no log do servidor; a resposta pública continua genérica (RNF02).
        current_app.logger.exception("Falha ao verificar o banco no /saude")
        db.session.rollback()
        banco = "indisponivel"
    status = 200 if banco == "ok" else 503
    return jsonify(
        status="ok" if status == 200 else "erro",
        banco=banco,
        verificado_em=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    ), status
