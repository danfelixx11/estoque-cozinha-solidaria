"""Testes unitários das regras de negócio (camada de serviço)."""
from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app import db
from app.models import EntregaFamilia, ItemEstoque, MovimentacaoEstoque
from app.services import (
    ErroValidacao,
    alertas_do_item,
    converter_quantidade,
    itens_com_alertas,
    registrar_entrega,
    registrar_movimentacao,
)

HOJE = date(2026, 12, 6)


def item(nome):
    return db.session.scalar(select(ItemEstoque).where(ItemEstoque.nome == nome))


# --- converter_quantidade -------------------------------------------------

@pytest.mark.parametrize("valor, esperado", [("1", 1), (" 8 ", 8), (6, 6)])
def test_converte_quantidade_valida(valor, esperado):
    assert converter_quantidade(valor) == esperado


@pytest.mark.parametrize("valor", ["", None, "abc", "2.5", "0", "-3", "10001"])
def test_rejeita_quantidade_invalida(valor):
    with pytest.raises(ErroValidacao) as erro:
        converter_quantidade(valor)
    assert erro.value.campo == "quantidade"


# --- registrar_movimentacao (RF02) -----------------------------------------

def test_saida_reduz_saldo(app):
    arroz = item("Arroz 5kg")
    mov = registrar_movimentacao(arroz.id, "saida", "2", "Almoço de domingo")
    assert arroz.saldo == 4
    assert mov.tipo == "saida" and mov.quantidade == 2
    assert mov.observacao == "Almoço de domingo"


def test_entrada_aumenta_saldo(app):
    feijao = item("Feijão carioca 1kg")
    registrar_movimentacao(feijao.id, "entrada", 10)
    assert feijao.saldo == 12


def test_saida_maior_que_saldo_e_bloqueada(app):
    arroz = item("Arroz 5kg")
    with pytest.raises(ErroValidacao) as erro:
        registrar_movimentacao(arroz.id, "saida", "8")
    assert erro.value.mensagem == "Quantidade maior que o saldo disponível. Informe um valor de 1 a 6."
    db.session.rollback()
    assert item("Arroz 5kg").saldo == 6
    assert db.session.scalar(select(MovimentacaoEstoque)) is None


def test_saida_de_item_sem_saldo_orienta_entrada(app):
    arroz = item("Arroz 5kg")
    registrar_movimentacao(arroz.id, "saida", 6)
    with pytest.raises(ErroValidacao, match="sem saldo"):
        registrar_movimentacao(arroz.id, "saida", 1)


def test_saida_de_todo_o_saldo_e_permitida(app):
    arroz = item("Arroz 5kg")
    registrar_movimentacao(arroz.id, "saida", 6)
    assert arroz.saldo == 0


@pytest.mark.parametrize("tipo", [None, "", "transferencia", "SAIDA"])
def test_tipo_invalido(app, tipo):
    with pytest.raises(ErroValidacao) as erro:
        registrar_movimentacao(item("Arroz 5kg").id, tipo, 1)
    assert erro.value.campo == "tipo"


@pytest.mark.parametrize("item_id", [None, "", "999", "abc"])
def test_item_inexistente(app, item_id):
    with pytest.raises(ErroValidacao) as erro:
        registrar_movimentacao(item_id, "saida", 1)
    assert erro.value.campo == "item"


def test_observacao_longa_e_cortada(app):
    mov = registrar_movimentacao(item("Arroz 5kg").id, "entrada", 1, "x" * 500)
    assert len(mov.observacao) == 200


# --- alertas_do_item (RF01) ------------------------------------------------

def test_alerta_estoque_baixo():
    feijao = ItemEstoque(nome="Feijão", unidade="un.", saldo=2, estoque_minimo=5)
    alertas = alertas_do_item(feijao, HOJE)
    assert [a.tipo for a in alertas] == ["estoque_baixo"]
    assert "faltam 3 un." in alertas[0].detalhe


def test_saldo_igual_ao_minimo_nao_gera_alerta():
    assert alertas_do_item(ItemEstoque(nome="X", unidade="un.", saldo=3, estoque_minimo=3), HOJE) == []


def test_alerta_validade_proxima():
    leite = ItemEstoque(nome="Leite", unidade="un.", saldo=12, estoque_minimo=6, validade=date(2026, 12, 10))
    alertas = alertas_do_item(leite, HOJE)
    assert alertas[0].rotulo == "Validade próxima"
    assert alertas[0].detalhe == "10/12/2026 (vence em 4 dias)"


@pytest.mark.parametrize(
    "dias, texto", [(0, "vence hoje"), (1, "vence amanhã"), (7, "vence em 7 dias")]
)
def test_textos_de_validade(dias, texto):
    x = ItemEstoque(nome="X", unidade="un.", saldo=9, estoque_minimo=1, validade=HOJE + timedelta(days=dias))
    assert texto in alertas_do_item(x, HOJE)[0].detalhe


def test_validade_distante_nao_gera_alerta():
    x = ItemEstoque(nome="X", unidade="un.", saldo=9, estoque_minimo=1, validade=HOJE + timedelta(days=8))
    assert alertas_do_item(x, HOJE) == []


def test_item_vencido():
    x = ItemEstoque(nome="X", unidade="un.", saldo=9, estoque_minimo=1, validade=HOJE - timedelta(days=1))
    assert alertas_do_item(x, HOJE)[0].rotulo == "Vencido"


def test_dois_alertas_no_mesmo_item():
    x = ItemEstoque(nome="X", unidade="un.", saldo=1, estoque_minimo=5, validade=HOJE + timedelta(days=2))
    assert {a.tipo for a in alertas_do_item(x, HOJE)} == {"estoque_baixo", "validade_proxima"}


def test_itens_com_alerta_aparecem_primeiro(app):
    nomes = [i.nome for i, _ in itens_com_alertas()]
    assert set(nomes[:2]) == {"Feijão carioca 1kg", "Leite integral 1L"}
    assert len(nomes) == 6


# --- registrar_entrega (RF03) -------------------------------------------------

def test_registra_entrega_normalizando_codigo(app):
    entrega = registrar_entrega(" f-012 ", "cesta", hoje=HOJE)
    assert entrega.codigo_familia == "F-012"


def test_bloqueia_entrega_duplicada_na_semana(app):
    segunda = date(2026, 11, 30)
    registrar_entrega("F-012", "cesta", hoje=segunda)
    with pytest.raises(ErroValidacao, match="já recebeu cesta nesta semana"):
        registrar_entrega("F-012", "cesta", hoje=HOJE)


def test_permite_tipo_diferente_e_semana_seguinte(app):
    registrar_entrega("F-012", "cesta", hoje=date(2026, 11, 30))
    registrar_entrega("F-012", "marmita", hoje=HOJE)
    registrar_entrega("F-012", "cesta", hoje=date(2026, 12, 7))
    assert db.session.query(EntregaFamilia).count() == 3


@pytest.mark.parametrize("codigo, tipo, campo", [
    ("", "cesta", "codigo_familia"),
    ("F 012; DROP", "cesta", "codigo_familia"),
    ("X" * 21, "cesta", "codigo_familia"),
    ("F-012", "doacao", "tipo"),
])
def test_entrega_invalida(app, codigo, tipo, campo):
    with pytest.raises(ErroValidacao) as erro:
        registrar_entrega(codigo, tipo, hoje=HOJE)
    assert erro.value.campo == campo


# --- validade do lote na entrada (ajuste da 1ª rodada de validação) ----------

def test_entrada_com_validade_mais_proxima_atualiza_alerta(app):
    arroz = item("Arroz 5kg")
    validade = date.today() + timedelta(days=3)
    mov = registrar_movimentacao(arroz.id, "entrada", 5, validade=validade.isoformat())
    assert mov.validade_lote == validade
    assert arroz.validade == validade
    assert alertas_do_item(arroz)[0].rotulo == "Validade próxima"


def test_entrada_com_validade_mais_distante_mantem_a_mais_proxima(app):
    leite = item("Leite integral 1L")
    validade_atual = leite.validade
    registrar_movimentacao(leite.id, "entrada", 6, validade=(date.today() + timedelta(days=60)).isoformat())
    assert leite.validade == validade_atual


def test_entrada_sem_validade_continua_permitida(app):
    mov = registrar_movimentacao(item("Arroz 5kg").id, "entrada", 1, validade="")
    assert mov.validade_lote is None


@pytest.mark.parametrize("valor, trecho", [("31/12/2026", "formato"), ("2020-01-01", "vencido")])
def test_validade_invalida(app, valor, trecho):
    with pytest.raises(ErroValidacao, match=trecho) as erro:
        registrar_movimentacao(item("Arroz 5kg").id, "entrada", 1, validade=valor)
    assert erro.value.campo == "validade"


def test_validade_e_ignorada_na_saida(app):
    arroz = item("Arroz 5kg")
    antes = arroz.validade
    mov = registrar_movimentacao(arroz.id, "saida", 1, validade="2020-01-01")
    assert mov.validade_lote is None and arroz.validade == antes
