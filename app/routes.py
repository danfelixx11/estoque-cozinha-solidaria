"""Camada de apresentação: rotas das telas do MVP."""
from datetime import date, datetime

from flask import Blueprint, current_app, flash, g, redirect, render_template, request, url_for
from sqlalchemy import select

from . import db
from .auth import login_obrigatorio
from .models import EntregaFamilia, ItemEstoque, MovimentacaoEstoque
from .services import ErroValidacao, itens_com_alertas, registrar_entrega, registrar_movimentacao

bp = Blueprint("principal", __name__)


def _resumo_alertas():
    itens = itens_com_alertas(dias_validade=current_app.config["DIAS_ALERTA_VALIDADE"])
    baixo = sum(1 for _, alertas in itens for a in alertas if a.tipo == "estoque_baixo")
    validade = sum(1 for _, alertas in itens for a in alertas if a.tipo == "validade_proxima")
    return itens, baixo, validade


@bp.route("/")
@login_obrigatorio
def menu():
    """Tela 1 — Menu inicial."""
    _, baixo, validade = _resumo_alertas()
    return render_template(
        "menu.html", alertas_baixo=baixo, alertas_validade=validade, atualizado_em=datetime.now()
    )


@bp.route("/movimentar", methods=["GET", "POST"])
@login_obrigatorio
def movimentar():
    """Tela 2 — Movimentar Estoque (funcionalidade central)."""
    itens = db.session.scalars(select(ItemEstoque).order_by(ItemEstoque.nome)).all()
    erros: dict[str, str] = {}
    dados = request.form if request.method == "POST" else {}

    if request.method == "POST":
        try:
            mov = registrar_movimentacao(
                item_id=dados.get("item_id"),
                tipo=dados.get("tipo"),
                quantidade=dados.get("quantidade"),
                observacao=dados.get("observacao"),
                usuario_id=g.usuario.id,
                validade=dados.get("validade"),
            )
        except ErroValidacao as erro:
            db.session.rollback()
            erros[erro.campo] = erro.mensagem
        else:
            descricao = "Saída" if mov.tipo == "saida" else "Entrada"
            flash(
                f"Movimentação registrada — {descricao} de {mov.quantidade} {mov.item.unidade} de {mov.item.nome}. "
                f"Novo saldo: {mov.item.saldo} {mov.item.unidade}",
                "sucesso",
            )
            return redirect(url_for("principal.estoque"))

    return render_template(
        "movimentar.html", itens=itens, erros=erros, dados=dados, hoje=date.today().isoformat()
    ), (422 if erros else 200)


@bp.route("/estoque")
@login_obrigatorio
def estoque():
    """Tela 3 — Estoque e Alertas."""
    itens, _, _ = _resumo_alertas()
    filtro = request.args.get("filtro", "todos")
    com_alerta = [par for par in itens if par[1]]
    sem_alerta = [par for par in itens if not par[1]]
    visiveis = {"com_alerta": com_alerta, "sem_alerta": sem_alerta}.get(filtro, itens)
    ultimas = db.session.scalars(
        select(MovimentacaoEstoque).order_by(MovimentacaoEstoque.id.desc()).limit(5)
    ).all()
    return render_template(
        "estoque.html",
        itens=visiveis,
        filtro=filtro,
        total=len(itens),
        total_com_alerta=len(com_alerta),
        total_sem_alerta=len(sem_alerta),
        ultimas=ultimas,
    )


@bp.route("/entregas", methods=["GET", "POST"])
@login_obrigatorio
def entregas():
    """Registro e consulta de entregas às famílias."""
    erros: dict[str, str] = {}
    dados = request.form if request.method == "POST" else {}
    if request.method == "POST":
        try:
            entrega = registrar_entrega(dados.get("codigo_familia"), dados.get("tipo"), usuario_id=g.usuario.id)
        except ErroValidacao as erro:
            db.session.rollback()
            erros[erro.campo] = erro.mensagem
        else:
            flash(f"Entrega de {entrega.tipo} registrada para a família {entrega.codigo_familia}.", "sucesso")
            return redirect(url_for("principal.entregas"))

    recentes = db.session.scalars(
        select(EntregaFamilia).order_by(EntregaFamilia.data_entrega.desc(), EntregaFamilia.id.desc()).limit(10)
    ).all()
    return render_template("entregas.html", erros=erros, dados=dados, recentes=recentes), (422 if erros else 200)
