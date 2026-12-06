"""Camada de dados: entidades do MVP."""
from datetime import date, datetime

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from . import db


class Usuario(db.Model):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(String(50), unique=True)
    nome: Mapped[str] = mapped_column(String(100))
    senha_hash: Mapped[str] = mapped_column(String(255))


class ItemEstoque(db.Model):
    __tablename__ = "itens_estoque"
    __table_args__ = (
        CheckConstraint("saldo >= 0", name="ck_saldo_nao_negativo"),
        CheckConstraint("estoque_minimo >= 0", name="ck_minimo_nao_negativo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(100), unique=True)
    unidade: Mapped[str] = mapped_column(String(10), default="un.")
    saldo: Mapped[int] = mapped_column(default=0)
    estoque_minimo: Mapped[int] = mapped_column(default=0)
    validade: Mapped[date | None] = mapped_column(default=None)

    movimentacoes: Mapped[list["MovimentacaoEstoque"]] = relationship(back_populates="item")


class MovimentacaoEstoque(db.Model):
    __tablename__ = "movimentacoes_estoque"
    __table_args__ = (
        CheckConstraint("quantidade > 0", name="ck_quantidade_positiva"),
        CheckConstraint("tipo IN ('entrada', 'saida')", name="ck_tipo_valido"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("itens_estoque.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    tipo: Mapped[str] = mapped_column(String(10))
    quantidade: Mapped[int]
    observacao: Mapped[str | None] = mapped_column(String(200))
    validade_lote: Mapped[date | None] = mapped_column(default=None)
    criado_em: Mapped[datetime] = mapped_column(default=datetime.now)

    item: Mapped[ItemEstoque] = relationship(back_populates="movimentacoes")


class EntregaFamilia(db.Model):
    __tablename__ = "entregas_familias"
    __table_args__ = (
        CheckConstraint("tipo IN ('marmita', 'cesta')", name="ck_tipo_entrega"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo_familia: Mapped[str] = mapped_column(String(20))
    tipo: Mapped[str] = mapped_column(String(10))
    data_entrega: Mapped[date] = mapped_column(default=date.today)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
