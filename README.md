# Plataforma de Gestão de Projectos

Aplicação web que transforma o template Excel *DigitalAgile Project Management* (23 abas) numa
plataforma multiutilizador: TAP → cronograma → EAP → físico-financeiro → custos → EVM → painel e alertas.

Stack: **Next.js 16** (App Router, Server Actions), **TypeScript**, **Tailwind CSS 4**,
**PostgreSQL** (Supabase em produção) com **Prisma 7**, testes com **Vitest**.

## Começar

Requisitos: Node 22+ e uma base PostgreSQL.

```bash
cp .env.example .env        # ajuste DATABASE_URL e SESSION_SECRET
npm install                 # também gera o cliente Prisma
npm run db:migrate          # cria as tabelas
npm run db:seed             # indicadores e moedas
npm run dev                 # http://localhost:3000 → Criar organização
```

| Comando | O que faz |
| --- | --- |
| `npm test` | Testes do motor de cálculo |
| `npm run typecheck` | Verificação de tipos |
| `npm run lint` | ESLint |
| `npm run build` | Build de produção |
| `npm run db:deploy` | Aplica migrações em produção |

## Estrutura

```
prisma/
  schema.prisma        modelo de dados do MVP (21 tabelas)
  catalogo.ts          17 indicadores do Painel de Controle e moedas
  seed.ts
src/lib/calc/          motor de cálculo, sem dependências de BD
  calendario.ts        dias úteis e feriados (substitui NETWORKDAYS)
  cronograma.ts        hierarquia EDT, CPM (TI/II/TT/IT + defasagem), folga, resumos
  fisicoFinanceiro.ts  distribuição mensal e curva S
  evm.ts               PV/EV/AC, CV, SV, CPI, SPI, EAC, VAC, validação, leitura
  indicadores.ts       situação OK / Atenção / Crítico
src/lib/auth/          sessão (iron-session), palavras-passe (scrypt), permissões e acesso aos dados
src/app/(conta)/       registo, entrar e sair
src/app/projetos/      lista, criação e TAP
src/proxy.ts           redirecciona para /entrar quem não tem sessão
```

## Estado

Entregue: esqueleto, base de dados, motor de cálculo testado, login com organizações e
permissões por papel, convites e membros dos projectos, ecrãs de projectos e TAP.

Cada organização vê só os seus dados. Quem cria um projecto fica como gerente. Admin e PMO da
organização vêem todos os projectos; os restantes só aqueles em que têm papel. Todas as acções no
servidor verificam a sessão e o papel, não só o ecrã.

O administrador convida pessoas em **Organização** (o link do convite é copiado e enviado à mão até
existir envio de e-mails) e o gerente junta-as aos projectos com um papel.

Próximas entregas do MVP: cronograma (tabela + Gantt), EAP e
dicionário, custos e linha de base, controle EVM, painel com alertas por e-mail, dashboard,
importação do Excel.
