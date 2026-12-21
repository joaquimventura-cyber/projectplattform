# Plataforma de Gestão de Projectos

Aplicação web que transforma o template Excel *DigitalAgile Project Management* (23 abas) numa
plataforma multiutilizador: TAP → cronograma → EAP → físico-financeiro → custos → EVM → painel e alertas.

Stack: **Python 3.13** e **Django 6.1**, **PostgreSQL** (Supabase em produção), páginas renderizadas
no servidor com **htmx** para a tabela do cronograma, **openpyxl** para importar o Excel e
**pytest** nos testes.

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

Em produção: `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` longa e aleatória, `DJANGO_ALLOWED_HOSTS`,
`DATABASE_URL` com `?sslmode=require` no Supabase, e `gunicorn plataforma.wsgi`.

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
templates/     páginas (Django templates)
static/        CSS e htmx
```

## Estado

Feito: login e permissões por papel, organização e convites, membros do projecto, TAP, cronograma
editável (linhas e colunas personalizadas, predecessoras como no Excel, cálculo de datas, folga e
caminho crítico, Gantt) e importação do cronograma a partir do Excel.

Próximas entregas do MVP: EAP e dicionário, custos e linha de base, físico-financeiro, controle EVM,
painel com alertas por e-mail, dashboard.
