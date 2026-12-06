# Controle de Estoque e Entregas — Cozinha Solidária Sabor do Bairro

MVP desenvolvido na disciplina de **Projeto de Software** para a Associação Comunitária e Cozinha Solidária Sabor do Bairro. O sistema substitui o caderno de anotações por uma aplicação web leve, pensada para o celular, que permite:

- **Registrar entradas e saídas de insumos** com conferência de saldo (RF02);
- **Ver alertas de estoque baixo e de validade próxima** (RF01);
- **Registrar entregas às famílias** e evitar duplicidade na semana (RF03).

Contexto: ODS 2 (Fome Zero e Agricultura Sustentável). O MVP não resolve a insegurança alimentar em si, mas ajuda a cozinha a aproveitar melhor o que recebe, reduzindo perdas por vencimento e falta de insumos no preparo.

> Todos os dados do repositório (itens, usuário e famílias) são **fictícios**.

## Tecnologias

| Camada | Tecnologia |
|---|---|
| Linguagem | Python 3.12 |
| Framework web | Flask 3.x (templates Jinja, mobile-first) |
| ORM | SQLAlchemy 2.x via Flask-SQLAlchemy |
| Banco de dados | PostgreSQL gerenciado em produção; SQLite em desenvolvimento e testes |
| Testes | pytest 8.x + pytest-cov |
| Integração contínua | GitHub Actions |

## Arquitetura

Arquitetura em camadas, cliente-servidor enxuta:

```
app/
  __init__.py   # fábrica da aplicação e configuração
  models.py     # camada de dados (itens_estoque, movimentacoes_estoque, entregas_familias, usuarios)
  services.py   # regras de negócio (saldo, validação de entradas, alertas)
  auth.py       # login, sessão e proteção CSRF (RNF01)
  routes.py     # camada de apresentação (rotas das telas)
  seed.py       # dados fictícios de demonstração
  templates/    # Tela 1 (menu), Tela 2 (movimentar), Tela 3 (estoque e alertas), entregas e login
tests/
  test_services.py     # testes unitários das regras de negócio
  test_integracao.py   # testes de integração das rotas com banco
```

## Requisitos atendidos

| Código | Requisito | Onde |
|---|---|---|
| RF01 | Alertas de estoque baixo e validade próxima | `services.alertas_do_item`, Tela 3 e aviso da Tela 1 |
| RF02 | Registrar entrada e saída com conferência de saldo | `services.registrar_movimentacao`, Tela 2 |
| RF03 | Registrar entregas às famílias sem duplicidade na semana | `services.registrar_entrega`, tela de entregas |
| RF04 | Consultar histórico de movimentações | Tela 3 (últimas movimentações) |
| RNF01 | Acesso apenas com sessão autenticada | `auth.login_obrigatorio`, senhas com hash |
| RNF02 | Validação de entradas no servidor, sem expor erros técnicos | `services.ErroValidacao`, CSRF |
| RNF03 | Interface leve e mobile-first | `static/estilo.css` |
| RNF04 | Acessibilidade: alvos de toque ≥ 44 px, rótulos visíveis, foco visível, alertas com texto + ícone + cor | templates e CSS |

## Como executar

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
flask --app app seed             # cria o banco e os dados fictícios
flask --app app run              # abre em http://127.0.0.1:5000
```

Usuário de demonstração (fictício): `voluntario` / `cozinha123`.

Para usar PostgreSQL, defina `DATABASE_URL` (ex.: `postgresql+psycopg://usuario:senha@host/banco`) e `SECRET_KEY` antes de rodar.

## Deploy e monitoramento

A aplicação está preparada para o [Render](https://render.com) pelo arquivo `render.yaml` (Blueprint):

- **Web service** Python 3.12 com `gunicorn wsgi:app`;
- **PostgreSQL gerenciado** (`DATABASE_URL` injetada automaticamente);
- `SECRET_KEY` gerada pelo próprio Render, cookies de sessão com `Secure` e `HttpOnly`;
- `INICIALIZAR_BANCO=1` cria as tabelas e os dados fictícios só se o banco estiver vazio.

**Monitoramento pós-lançamento:** o endpoint público `GET /saude` responde `200` com `{"status": "ok", "banco": "ok"}` quando a aplicação e o banco estão no ar, e `503` quando o banco falha. Ele é usado pelo *health check* do Render (reinicia a instância com falha) e por um monitor externo de disponibilidade (UptimeRobot), que verifica a URL a cada 5 minutos e envia alerta por e-mail se o sistema cair. Os logs de acesso do gunicorn ficam disponíveis no painel do Render.

## Testes

```bash
pytest --cov=app --cov-report=term-missing
```

## Fluxo de trabalho

- Commits seguem o padrão [Conventional Commits](https://www.conventionalcommits.org/pt-br/) (`feat:`, `fix:`, `test:`, `docs:`, `ci:`, `chore:`).
- Cada funcionalidade é desenvolvida em uma branch `feat/...` e integrada à `main` por Pull Request, após auto-revisão e testes verdes no CI.
