# Plataforma de Gestão de Projectos

Aplicação web que transforma o template Excel *DigitalAgile Project Management* (23 abas) numa
plataforma multiutilizador: TAP → cronograma → EAP → físico-financeiro → custos → EVM → painel e alertas.

Stack: **Python 3.13** e **Django 6.1**, **PostgreSQL** (Supabase em produção), páginas renderizadas
no servidor com **htmx** para a tabela do cronograma, **openpyxl** para importar o Excel e
**pytest** nos testes.


**Uso local no Windows:** ver [INSTALAR-WINDOWS.md](INSTALAR-WINDOWS.md) (Python + SQLite, sem PostgreSQL).

## Começar

Requisitos: Python 3.12+ e uma base PostgreSQL.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # ajuste DATABASE_URL
python manage.py migrate      # cria as tabelas e carrega indicadores e moedas
python manage.py runserver    # http://localhost:8000
```

Abra `/registar/` para criar a organização e o primeiro administrador.

| Comando | O que faz |
| --- | --- |
| `pytest` | Testes (motor de cálculo, contas, projectos, cronograma e importação) |
| `ruff check .` | Lint |
| `python manage.py makemigrations` | Gera migrações depois de mudar os modelos |
| `python manage.py collectstatic` | Prepara CSS e JS para produção |
| `python manage.py enviar_alertas` | Envia os alertas críticos do dia (agendar uma vez por dia) |

Em produção: `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` longa e aleatória, `DJANGO_ALLOWED_HOSTS`,
`DATABASE_URL` com `?sslmode=require` no Supabase, e `gunicorn plataforma.wsgi`.

Alertas por e-mail: defina `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`,
`DEFAULT_FROM_EMAIL` e `PLATAFORMA_URL` (ver `.env.example`) e agende `python manage.py enviar_alertas`
uma vez por dia (cron, por exemplo `0 7 * * *`). Sem `EMAIL_HOST` os e-mails só aparecem no registo.

Assistente de IA: defina `ANTHROPIC_API_KEY` (ou corra `python manage.py configurar_ia`); `IA_MODELO` muda o modelo.
As respostas chegam aos poucos e podem demorar mais de um minuto: com gunicorn use `--threads 4 --timeout 180`.
Só é enviado o que se escreve no assistente, nunca os dados dos projectos.

## Estrutura

```
calc/          motor de cálculo, sem base de dados (testado à parte)
  calendario.py        dias úteis e feriados (substitui NETWORKDAYS)
  cronograma.py        hierarquia EDT, CPM (TI/II/TT/IT + defasagem), folga, resumos
  predecessoras.py     "2;3II+1;4TT-2" como no Excel e no MS Project
  fisico_financeiro.py distribuição mensal e curva S
  evm.py               PV/EV/AC, CV, SV, CPI, SPI, EAC, VAC, validação, leitura
  indicadores.py       situação OK / Atenção / Crítico
contas/        organização, utilizadores, login, convites e matriz de permissões
projetos/      projectos, TAP, membros, indicadores, EVM, catálogo (17 indicadores, 5 moedas)
cronograma/    atividades, dependências, colunas personalizadas, EAP, custos e linha de base
  edicao.py            acrescentar, inserir, subtarefa, mudar nível e apagar linhas
  servico.py           validar, calcular e gravar o cronograma
  excel.py             importar a folha "02 Cronograma" do template
  gantt.py             Gantt em SVG
  planeamento.py       EAP, dicionário, orçamento e linha de base
  evm.py               medições EVM contra a linha de base e curva S
  painel.py            indicadores, metas, situação e envio dos alertas
  exportar.py          exportação do projecto para Excel, com as folhas do template
assistente/    assistente de IA em gestão de projectos (Claude, com pesquisa na internet)
  agente.py            instruções, pedido ao serviço de IA, fontes e erros
  formatar.py          Markdown das respostas para HTML seguro
templates/     páginas (Django templates)
static/        CSS (cores no topo de app.css), modo nocturno (js/tema.js) e htmx
```

## Estado

Feito: login e permissões por papel, organização e convites, membros do projecto, TAP, cronograma
editável (linhas e colunas personalizadas, predecessoras como no Excel, cálculo de datas, folga e
caminho crítico, Gantt) com importação do Excel, EAP e dicionário, orçamento, linha de base,
controlo EVM, painel de controlo com alertas por e-mail, dashboard e exportação para Excel.

A exportação (botão "Exportar Excel" nas abas do projecto) gera um .xlsx com as folhas do template: TAP,
painel, cronograma, EAP e dicionário, linha de base, físico-financeiro, custos e controlo EVM. As folhas
"02 Cronograma", "02d Dicionário EAP" e "03 Custos" voltam a ser importadas sem alterações.

Fase 2: ágil (Scrum/Kanban), riscos, marcos, encerramento, portfólio.
