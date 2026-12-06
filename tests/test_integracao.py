"""Testes de integração: rotas + regras + banco, simulando o uso das telas."""
from sqlalchemy import select

from app import db
from app.models import ItemEstoque, MovimentacaoEstoque

from .conftest import extrair_csrf


def arroz_id():
    return db.session.scalar(select(ItemEstoque.id).where(ItemEstoque.nome == "Arroz 5kg"))


# --- RNF01: autenticação ------------------------------------------------------

def test_telas_exigem_login(client):
    for rota in ["/", "/movimentar", "/estoque", "/entregas"]:
        resposta = client.get(rota)
        assert resposta.status_code == 302
        assert "/login" in resposta.headers["Location"]


def test_login_com_senha_errada(client):
    pagina = client.get("/login").get_data(as_text=True)
    resposta = client.post("/login", data={"login": "voluntario", "senha": "x", "csrf_token": extrair_csrf(pagina)})
    assert resposta.status_code == 401
    assert "Usuário ou senha incorretos." in resposta.get_data(as_text=True)


def test_login_redireciona_para_destino_interno(client):
    pagina = client.get("/login").get_data(as_text=True)
    resposta = client.post(
        "/login?proximo=/estoque",
        data={"login": "voluntario", "senha": "cozinha123", "csrf_token": extrair_csrf(pagina)},
    )
    assert resposta.headers["Location"].endswith("/estoque")


def test_login_ignora_redirecionamento_externo(client):
    pagina = client.get("/login").get_data(as_text=True)
    resposta = client.post(
        "/login?proximo=//site-malicioso.com",
        data={"login": "voluntario", "senha": "cozinha123", "csrf_token": extrair_csrf(pagina)},
    )
    assert resposta.headers["Location"] == "/"


def test_logout_encerra_sessao(logado):
    pagina = logado.get("/").get_data(as_text=True)
    logado.post("/logout", data={"csrf_token": extrair_csrf(pagina)})
    assert logado.get("/").status_code == 302


# --- RNF02: proteção de entradas ----------------------------------------------

def test_post_sem_csrf_e_rejeitado(logado):
    resposta = logado.post("/movimentar", data={"tipo": "saida", "item_id": arroz_id(), "quantidade": "1"})
    assert resposta.status_code == 400
    assert db.session.scalar(select(MovimentacaoEstoque)) is None


def test_pagina_inexistente_tem_mensagem_amigavel(logado):
    resposta = logado.get("/nao-existe")
    assert resposta.status_code == 404
    assert "Página não encontrada." in resposta.get_data(as_text=True)


# --- Tela 1 -------------------------------------------------------------------

def test_menu_mostra_alertas_e_acoes(logado):
    html = logado.get("/").get_data(as_text=True)
    assert "2 alertas ativos" in html
    assert "1 item com estoque baixo · 1 item com validade próxima" in html
    for acao in ["Movimentar Estoque", "Entregas às Famílias", "Estoque e Alertas"]:
        assert acao in html


# --- Tela 2 → Tela 3: fluxo central (RF02) --------------------------------------

def test_fluxo_central_registrar_saida(logado):
    pagina = logado.get("/movimentar").get_data(as_text=True)
    assert "Arroz 5kg — saldo 6 un. · mínimo 3 un." in pagina
    resposta = logado.post(
        "/movimentar",
        data={"tipo": "saida", "item_id": arroz_id(), "quantidade": "2", "csrf_token": extrair_csrf(pagina)},
        follow_redirects=True,
    )
    html = resposta.get_data(as_text=True)
    assert resposta.request.path == "/estoque"
    assert "Movimentação registrada — Saída de 2 un. de Arroz 5kg. Novo saldo: 4 un." in html
    assert db.session.get(ItemEstoque, arroz_id()).saldo == 4


def test_fluxo_central_saldo_insuficiente_mostra_erro(logado):
    pagina = logado.get("/movimentar").get_data(as_text=True)
    resposta = logado.post(
        "/movimentar",
        data={"tipo": "saida", "item_id": arroz_id(), "quantidade": "8", "csrf_token": extrair_csrf(pagina)},
    )
    html = resposta.get_data(as_text=True)
    assert resposta.status_code == 422
    assert "Quantidade maior que o saldo disponível. Informe um valor de 1 a 6." in html
    assert 'aria-invalid="true"' in html
    assert db.session.get(ItemEstoque, arroz_id()).saldo == 6


def test_formulario_mantem_dados_apos_erro(logado):
    pagina = logado.get("/movimentar").get_data(as_text=True)
    html = logado.post(
        "/movimentar",
        data={"tipo": "saida", "item_id": arroz_id(), "quantidade": "8", "observacao": "teste", "csrf_token": extrair_csrf(pagina)},
    ).get_data(as_text=True)
    assert 'value="saida" checked' in html
    assert 'value="teste"' in html


# --- Tela 3 (RF01 / RNF04) ----------------------------------------------------

def test_estoque_alertas_tem_texto_alem_da_cor(logado):
    html = logado.get("/estoque").get_data(as_text=True)
    assert "Validade próxima" in html and "Estoque baixo" in html and "Sem alerta" in html
    assert "faltam 3 un." in html
    assert "Todos (6)" in html and "Com alerta (2)" in html and "Sem alerta (4)" in html


def test_filtro_com_alerta(logado):
    html = logado.get("/estoque?filtro=com_alerta").get_data(as_text=True)
    assert "Leite integral 1L" in html and "Feijão carioca 1kg" in html
    assert "Macarrão 500g" not in html


def test_filtro_sem_alerta(logado):
    html = logado.get("/estoque?filtro=sem_alerta").get_data(as_text=True)
    assert "Macarrão 500g" in html and "Feijão carioca 1kg" not in html


# --- Entregas (RF03) ----------------------------------------------------------

def test_registrar_entrega_e_bloquear_duplicada(logado):
    pagina = logado.get("/entregas").get_data(as_text=True)
    token = extrair_csrf(pagina)
    ok = logado.post("/entregas", data={"codigo_familia": "F-012", "tipo": "cesta", "csrf_token": token}, follow_redirects=True)
    assert "Entrega de cesta registrada para a família F-012." in ok.get_data(as_text=True)
    dup = logado.post("/entregas", data={"codigo_familia": "F-012", "tipo": "cesta", "csrf_token": token})
    assert dup.status_code == 422
    assert "já recebeu cesta nesta semana" in dup.get_data(as_text=True)


# --- Ajustes da 1ª rodada de validação ----------------------------------------

def test_tela2_tem_busca_de_insumo_e_validade_do_lote(logado):
    html = logado.get("/movimentar").get_data(as_text=True)
    assert 'id="busca_insumo"' in html and 'type="date"' in html


def test_entrada_de_doacao_com_validade_aparece_no_historico(logado):
    from datetime import date, timedelta

    validade = date.today() + timedelta(days=30)
    pagina = logado.get("/movimentar").get_data(as_text=True)
    html = logado.post(
        "/movimentar",
        data={"tipo": "entrada", "item_id": arroz_id(), "quantidade": "3",
              "validade": validade.isoformat(), "csrf_token": extrair_csrf(pagina)},
        follow_redirects=True,
    ).get_data(as_text=True)
    assert "Entrada de 3 un. de Arroz 5kg. Novo saldo: 9 un." in html
    assert f"validade {validade:%d/%m/%Y}" in html


def test_entrada_com_lote_vencido_mostra_erro(logado):
    pagina = logado.get("/movimentar").get_data(as_text=True)
    resposta = logado.post(
        "/movimentar",
        data={"tipo": "entrada", "item_id": arroz_id(), "quantidade": "3",
              "validade": "2020-01-01", "csrf_token": extrair_csrf(pagina)},
    )
    assert resposta.status_code == 422
    assert "Este lote já está vencido" in resposta.get_data(as_text=True)
