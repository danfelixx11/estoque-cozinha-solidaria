"""Regras de negócio do MVP (camada de serviço).

Toda validação de entrada é feita aqui, no servidor, mesmo que a interface
também oriente o usuário (RNF02).
"""
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select

from . import db
from .models import EntregaFamilia, ItemEstoque, MovimentacaoEstoque

TIPOS_MOVIMENTACAO = ("entrada", "saida")
TIPOS_ENTREGA = ("marmita", "cesta")
QUANTIDADE_MAXIMA = 10_000


class ErroValidacao(ValueError):
    """Erro de entrada do usuário, com mensagem clara e sem detalhes técnicos."""

    def __init__(self, campo: str, mensagem: str):
        super().__init__(mensagem)
        self.campo = campo
        self.mensagem = mensagem


@dataclass(frozen=True)
class Alerta:
    tipo: str  # "estoque_baixo" ou "validade_proxima"
    rotulo: str
    detalhe: str


def converter_quantidade(valor: str | int | None) -> int:
    """Converte e valida a quantidade informada no formulário."""
    if valor is None or str(valor).strip() == "":
        raise ErroValidacao("quantidade", "Informe a quantidade.")
    try:
        quantidade = int(str(valor).strip())
    except ValueError:
        raise ErroValidacao("quantidade", "Informe a quantidade usando apenas números inteiros.")
    if quantidade <= 0:
        raise ErroValidacao("quantidade", "A quantidade deve ser maior que zero.")
    if quantidade > QUANTIDADE_MAXIMA:
        raise ErroValidacao("quantidade", f"Informe uma quantidade de até {QUANTIDADE_MAXIMA}.")
    return quantidade


def converter_validade(valor: str | date | None, hoje: date | None = None) -> date | None:
    """Converte a validade do lote (AAAA-MM-DD, formato do campo de data). Vazio = não informada."""
    if valor is None or (isinstance(valor, str) and valor.strip() == ""):
        return None
    if isinstance(valor, date):
        validade = valor
    else:
        try:
            validade = date.fromisoformat(valor.strip())
        except ValueError:
            raise ErroValidacao("validade", "Informe a validade no formato dia/mês/ano.")
    if validade < (hoje or date.today()):
        raise ErroValidacao("validade", "Este lote já está vencido. Confira a data antes de registrar.")
    return validade


def registrar_movimentacao(
    item_id: int | str | None,
    tipo: str | None,
    quantidade: str | int | None,
    observacao: str | None = None,
    usuario_id: int | None = None,
    validade: str | date | None = None,
    hoje: date | None = None,
) -> MovimentacaoEstoque:
    """Registra uma entrada ou saída e atualiza o saldo do item (RF02).

    Em entradas, a validade do lote recebido é opcional; quando informada,
    o item passa a considerar a validade mais próxima para os alertas.
    """
    if tipo not in TIPOS_MOVIMENTACAO:
        raise ErroValidacao("tipo", "Escolha se é uma saída ou uma entrada.")

    try:
        item = db.session.get(ItemEstoque, int(item_id)) if item_id else None
    except (TypeError, ValueError):
        item = None
    if item is None:
        raise ErroValidacao("item", "Selecione um insumo da lista.")

    qtd = converter_quantidade(quantidade)

    if tipo == "saida" and qtd > item.saldo:
        if item.saldo == 0:
            raise ErroValidacao("quantidade", "Este insumo está sem saldo. Registre uma entrada primeiro.")
        raise ErroValidacao(
            "quantidade",
            f"Quantidade maior que o saldo disponível. Informe um valor de 1 a {item.saldo}.",
        )

    validade_lote = converter_validade(validade, hoje) if tipo == "entrada" else None
    observacao = (observacao or "").strip()[:200] or None

    item.saldo = item.saldo + qtd if tipo == "entrada" else item.saldo - qtd
    if validade_lote and (item.validade is None or validade_lote < item.validade):
        item.validade = validade_lote
    movimentacao = MovimentacaoEstoque(
        item=item,
        tipo=tipo,
        quantidade=qtd,
        observacao=observacao,
        usuario_id=usuario_id,
        validade_lote=validade_lote,
    )
    db.session.add(movimentacao)
    db.session.commit()
    return movimentacao


def alertas_do_item(item: ItemEstoque, hoje: date | None = None, dias_validade: int = 7) -> list[Alerta]:
    """Calcula os alertas de um item (RF01)."""
    hoje = hoje or date.today()
    alertas: list[Alerta] = []

    if item.validade is not None:
        dias = (item.validade - hoje).days
        if dias < 0:
            alertas.append(Alerta("validade_proxima", "Vencido", f"venceu em {item.validade:%d/%m/%Y}"))
        elif dias <= dias_validade:
            quando = "vence hoje" if dias == 0 else ("vence amanhã" if dias == 1 else f"vence em {dias} dias")
            alertas.append(Alerta("validade_proxima", "Validade próxima", f"{item.validade:%d/%m/%Y} ({quando})"))

    if item.saldo < item.estoque_minimo:
        faltam = item.estoque_minimo - item.saldo
        alertas.append(
            Alerta(
                "estoque_baixo",
                "Estoque baixo",
                f"saldo {item.saldo} {item.unidade} · mínimo {item.estoque_minimo} {item.unidade} · faltam {faltam} {item.unidade}",
            )
        )
    return alertas


def itens_com_alertas(hoje: date | None = None, dias_validade: int = 7) -> list[tuple[ItemEstoque, list[Alerta]]]:
    """Lista os itens com seus alertas, mostrando primeiro os que precisam de atenção."""
    itens = db.session.scalars(select(ItemEstoque).order_by(ItemEstoque.nome)).all()
    resultado = [(item, alertas_do_item(item, hoje, dias_validade)) for item in itens]
    return sorted(resultado, key=lambda par: (len(par[1]) == 0, par[0].nome))


def registrar_entrega(
    codigo_familia: str | None, tipo: str | None, usuario_id: int | None = None, hoje: date | None = None
) -> EntregaFamilia:
    """Registra uma entrega e impede duplicidade do mesmo tipo na mesma semana (RF03)."""
    hoje = hoje or date.today()
    codigo = (codigo_familia or "").strip().upper()
    if not codigo:
        raise ErroValidacao("codigo_familia", "Informe o código da família.")
    if len(codigo) > 20 or not codigo.replace("-", "").isalnum():
        raise ErroValidacao("codigo_familia", "Use apenas letras, números e hífen no código (até 20 caracteres).")
    if tipo not in TIPOS_ENTREGA:
        raise ErroValidacao("tipo", "Escolha marmita ou cesta.")

    inicio_semana = hoje - timedelta(days=hoje.weekday())
    ja_entregue = db.session.scalar(
        select(EntregaFamilia).where(
            EntregaFamilia.codigo_familia == codigo,
            EntregaFamilia.tipo == tipo,
            EntregaFamilia.data_entrega >= inicio_semana,
            EntregaFamilia.data_entrega <= hoje,
        )
    )
    if ja_entregue:
        raise ErroValidacao(
            "codigo_familia",
            f"A família {codigo} já recebeu {tipo} nesta semana ({ja_entregue.data_entrega:%d/%m}).",
        )

    entrega = EntregaFamilia(codigo_familia=codigo, tipo=tipo, data_entrega=hoje, usuario_id=usuario_id)
    db.session.add(entrega)
    db.session.commit()
    return entrega
