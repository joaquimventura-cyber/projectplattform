-- CreateEnum
CREATE TYPE "papel_org" AS ENUM ('ADMIN', 'PMO', 'MEMBRO');

-- CreateEnum
CREATE TYPE "papel_projeto" AS ENUM ('GERENTE', 'PATROCINADOR', 'PMO', 'EQUIPA', 'PRODUCT_OWNER', 'COMITE');

-- CreateEnum
CREATE TYPE "metodologia" AS ENUM ('PREDITIVA', 'SCRUM', 'KANBAN', 'HIBRIDA');

-- CreateEnum
CREATE TYPE "estado_projeto" AS ENUM ('RASCUNHO', 'ATIVO', 'ENCERRADO', 'ARQUIVADO');

-- CreateEnum
CREATE TYPE "tipo_atividade" AS ENUM ('RESUMO', 'ATIVIDADE', 'MARCO');

-- CreateEnum
CREATE TYPE "tipo_dependencia" AS ENUM ('TI', 'II', 'TT', 'IT');

-- CreateEnum
CREATE TYPE "metodo_ev" AS ENUM ('AVANCO', 'EV_INFORMADO');

-- CreateEnum
CREATE TYPE "sentido_indicador" AS ENUM ('MAIOR_MELHOR', 'MENOR_MELHOR');

-- CreateTable
CREATE TABLE "organizacao" (
    "id" UUID NOT NULL,
    "nome" TEXT NOT NULL,
    "moeda_padrao" CHAR(3) NOT NULL DEFAULT 'USD',
    "calendario_padrao_id" UUID,
    "criado_em" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "atualizado_em" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "organizacao_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "utilizador" (
    "id" UUID NOT NULL,
    "organizacao_id" UUID NOT NULL,
    "nome" TEXT NOT NULL,
    "email" TEXT NOT NULL,
    "senha_hash" TEXT,
    "papel_org" "papel_org" NOT NULL DEFAULT 'MEMBRO',
    "ativo" BOOLEAN NOT NULL DEFAULT true,
    "criado_em" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "atualizado_em" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "utilizador_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "membro_projeto" (
    "id" UUID NOT NULL,
    "projeto_id" UUID NOT NULL,
    "utilizador_id" UUID NOT NULL,
    "papel" "papel_projeto" NOT NULL,
    "recebe_alertas" BOOLEAN NOT NULL DEFAULT false,
    "criado_em" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "membro_projeto_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "calendario" (
    "id" UUID NOT NULL,
    "organizacao_id" UUID NOT NULL,
    "nome" TEXT NOT NULL,
    "dias_uteis" INTEGER[] DEFAULT ARRAY[1, 2, 3, 4, 5]::INTEGER[],

    CONSTRAINT "calendario_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "feriado" (
    "id" UUID NOT NULL,
    "calendario_id" UUID NOT NULL,
    "data" DATE NOT NULL,
    "descricao" TEXT,

    CONSTRAINT "feriado_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "moeda" (
    "codigo_iso" CHAR(3) NOT NULL,
    "nome" TEXT NOT NULL,

    CONSTRAINT "moeda_pkey" PRIMARY KEY ("codigo_iso")
);

-- CreateTable
CREATE TABLE "taxa_cambio" (
    "id" UUID NOT NULL,
    "moeda" CHAR(3) NOT NULL,
    "unidades_por_usd" DECIMAL(19,6) NOT NULL,
    "data_ref" DATE NOT NULL,
    "fonte" TEXT,

    CONSTRAINT "taxa_cambio_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "projeto" (
    "id" UUID NOT NULL,
    "organizacao_id" UUID NOT NULL,
    "nome" TEXT NOT NULL,
    "metodologia" "metodologia" NOT NULL DEFAULT 'PREDITIVA',
    "moeda_projeto" CHAR(3) NOT NULL DEFAULT 'BRL',
    "moeda_reporte" CHAR(3) NOT NULL DEFAULT 'USD',
    "calendario_id" UUID,
    "estado" "estado_projeto" NOT NULL DEFAULT 'RASCUNHO',
    "data_referencia" DATE,
    "criado_em" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "atualizado_em" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "projeto_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "termo_abertura" (
    "id" UUID NOT NULL,
    "projeto_id" UUID NOT NULL,
    "elaborado_por" TEXT,
    "organizacao_contexto" TEXT,
    "problema" TEXT,
    "objetivo" TEXT,
    "beneficio" TEXT,
    "escopo_incluido" TEXT,
    "exclusoes" TEXT,
    "stakeholders" TEXT,
    "patrocinador" TEXT,
    "gerente" TEXT,
    "premissas" TEXT,
    "restricoes" TEXT,
    "criterios_sucesso" TEXT,
    "horizonte_meses" INTEGER,
    "inicio_referencia" DATE,
    "data_entrega_comprometida" DATE,
    "aprovado_por" TEXT,
    "aprovado_em" TIMESTAMP(3),
    "atualizado_em" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "termo_abertura_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "atividade" (
    "id" UUID NOT NULL,
    "projeto_id" UUID NOT NULL,
    "id_exibicao" INTEGER NOT NULL,
    "edt" TEXT NOT NULL,
    "nome" TEXT NOT NULL,
    "pai_id" UUID,
    "ordem" INTEGER NOT NULL,
    "duracao_dias" INTEGER,
    "inicio_minimo" DATE,
    "termino_informado" DATE,
    "marco" BOOLEAN NOT NULL DEFAULT false,
    "pct_concluido" DECIMAL(5,2) NOT NULL DEFAULT 0,
    "custo_informado" DECIMAL(19,4),
    "recursos" TEXT,
    "calc_inicio" DATE,
    "calc_termino" DATE,
    "calc_duracao" INTEGER,
    "calc_custo" DECIMAL(19,4),
    "calc_tipo" "tipo_atividade",
    "calc_folga" INTEGER,
    "criado_em" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "atualizado_em" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "atividade_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "dependencia" (
    "id" UUID NOT NULL,
    "predecessora_id" UUID NOT NULL,
    "sucessora_id" UUID NOT NULL,
    "tipo" "tipo_dependencia" NOT NULL DEFAULT 'TI',
    "defasagem_dias" INTEGER NOT NULL DEFAULT 0,

    CONSTRAINT "dependencia_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "dicionario_eap" (
    "id" UUID NOT NULL,
    "atividade_id" UUID NOT NULL,
    "descricao" TEXT,
    "entregavel" TEXT,
    "criterio_aceitacao" TEXT,
    "responsavel" TEXT,
    "dependencias" TEXT,
    "premissas_restricoes" TEXT,
    "evidencia" TEXT,
    "estado" TEXT,

    CONSTRAINT "dicionario_eap_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "linha_custo" (
    "id" UUID NOT NULL,
    "projeto_id" UUID NOT NULL,
    "atividade_id" UUID,
    "categoria" TEXT,
    "tecnica" TEXT,
    "custo_base" DECIMAL(19,4) NOT NULL,
    "reserva_pct" DECIMAL(5,2) NOT NULL DEFAULT 0,
    "premissa" TEXT,
    "risco" TEXT,

    CONSTRAINT "linha_custo_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "linha_base" (
    "id" UUID NOT NULL,
    "projeto_id" UUID NOT NULL,
    "versao" INTEGER NOT NULL,
    "motivo" TEXT,
    "aprovado_por" TEXT,
    "aprovado_em" TIMESTAMP(3),
    "ativa" BOOLEAN NOT NULL DEFAULT false,
    "criado_em" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "linha_base_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "linha_base_item" (
    "id" UUID NOT NULL,
    "linha_base_id" UUID NOT NULL,
    "atividade_id" UUID NOT NULL,
    "inicio" DATE,
    "termino" DATE,
    "custo" DECIMAL(19,4),
    "peso_fisico" DECIMAL(9,6),

    CONSTRAINT "linha_base_item_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "distribuicao_mensal" (
    "id" UUID NOT NULL,
    "linha_base_id" UUID NOT NULL,
    "atividade_id" UUID NOT NULL,
    "mes" DATE NOT NULL,
    "fisico_pct" DECIMAL(9,6) NOT NULL,
    "financeiro" DECIMAL(19,4) NOT NULL,

    CONSTRAINT "distribuicao_mensal_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "medicao_evm" (
    "id" UUID NOT NULL,
    "projeto_id" UUID NOT NULL,
    "periodo" INTEGER NOT NULL,
    "metodo" "metodo_ev" NOT NULL DEFAULT 'AVANCO',
    "ac_acumulado" DECIMAL(19,4),
    "ev_informado" DECIMAL(19,4),
    "avanco_validado_pct" DECIMAL(7,4),
    "acao_manual" TEXT,
    "data_medicao" DATE,
    "criado_em" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "atualizado_em" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "medicao_evm_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "indicador" (
    "codigo" TEXT NOT NULL,
    "nome" TEXT NOT NULL,
    "metodologias" TEXT NOT NULL,
    "sentido" "sentido_indicador" NOT NULL,
    "meta_padrao" DECIMAL(19,4),
    "limite_padrao" DECIMAL(19,4),
    "alerta_padrao" BOOLEAN NOT NULL DEFAULT false,
    "descricao" TEXT,

    CONSTRAINT "indicador_pkey" PRIMARY KEY ("codigo")
);

-- CreateTable
CREATE TABLE "meta_indicador" (
    "id" UUID NOT NULL,
    "projeto_id" UUID NOT NULL,
    "indicador_codigo" TEXT NOT NULL,
    "meta" DECIMAL(19,4),
    "limite_critico" DECIMAL(19,4),
    "alerta_email" BOOLEAN NOT NULL DEFAULT false,

    CONSTRAINT "meta_indicador_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "alerta_enviado" (
    "id" UUID NOT NULL,
    "projeto_id" UUID NOT NULL,
    "indicador_codigo" TEXT NOT NULL,
    "data" DATE NOT NULL,
    "valor" DECIMAL(19,4),
    "situacao" TEXT NOT NULL,
    "destinatarios" TEXT NOT NULL,

    CONSTRAINT "alerta_enviado_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "importacao" (
    "id" UUID NOT NULL,
    "projeto_id" UUID,
    "ficheiro" TEXT NOT NULL,
    "estado" TEXT NOT NULL,
    "erros" JSONB,
    "importado_em" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "importacao_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE UNIQUE INDEX "utilizador_email_key" ON "utilizador"("email");

-- CreateIndex
CREATE UNIQUE INDEX "membro_projeto_projeto_id_utilizador_id_papel_key" ON "membro_projeto"("projeto_id", "utilizador_id", "papel");

-- CreateIndex
CREATE UNIQUE INDEX "feriado_calendario_id_data_key" ON "feriado"("calendario_id", "data");

-- CreateIndex
CREATE UNIQUE INDEX "taxa_cambio_moeda_data_ref_key" ON "taxa_cambio"("moeda", "data_ref");

-- CreateIndex
CREATE INDEX "projeto_organizacao_id_idx" ON "projeto"("organizacao_id");

-- CreateIndex
CREATE UNIQUE INDEX "termo_abertura_projeto_id_key" ON "termo_abertura"("projeto_id");

-- CreateIndex
CREATE UNIQUE INDEX "atividade_projeto_id_id_exibicao_key" ON "atividade"("projeto_id", "id_exibicao");

-- CreateIndex
CREATE UNIQUE INDEX "atividade_projeto_id_edt_key" ON "atividade"("projeto_id", "edt");

-- CreateIndex
CREATE UNIQUE INDEX "dependencia_predecessora_id_sucessora_id_key" ON "dependencia"("predecessora_id", "sucessora_id");

-- CreateIndex
CREATE UNIQUE INDEX "dicionario_eap_atividade_id_key" ON "dicionario_eap"("atividade_id");

-- CreateIndex
CREATE UNIQUE INDEX "linha_base_projeto_id_versao_key" ON "linha_base"("projeto_id", "versao");

-- CreateIndex
CREATE UNIQUE INDEX "linha_base_item_linha_base_id_atividade_id_key" ON "linha_base_item"("linha_base_id", "atividade_id");

-- CreateIndex
CREATE UNIQUE INDEX "distribuicao_mensal_linha_base_id_atividade_id_mes_key" ON "distribuicao_mensal"("linha_base_id", "atividade_id", "mes");

-- CreateIndex
CREATE UNIQUE INDEX "medicao_evm_projeto_id_periodo_key" ON "medicao_evm"("projeto_id", "periodo");

-- CreateIndex
CREATE UNIQUE INDEX "meta_indicador_projeto_id_indicador_codigo_key" ON "meta_indicador"("projeto_id", "indicador_codigo");

-- CreateIndex
CREATE UNIQUE INDEX "alerta_enviado_projeto_id_indicador_codigo_data_key" ON "alerta_enviado"("projeto_id", "indicador_codigo", "data");

-- AddForeignKey
ALTER TABLE "utilizador" ADD CONSTRAINT "utilizador_organizacao_id_fkey" FOREIGN KEY ("organizacao_id") REFERENCES "organizacao"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "membro_projeto" ADD CONSTRAINT "membro_projeto_projeto_id_fkey" FOREIGN KEY ("projeto_id") REFERENCES "projeto"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "membro_projeto" ADD CONSTRAINT "membro_projeto_utilizador_id_fkey" FOREIGN KEY ("utilizador_id") REFERENCES "utilizador"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "calendario" ADD CONSTRAINT "calendario_organizacao_id_fkey" FOREIGN KEY ("organizacao_id") REFERENCES "organizacao"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "feriado" ADD CONSTRAINT "feriado_calendario_id_fkey" FOREIGN KEY ("calendario_id") REFERENCES "calendario"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "taxa_cambio" ADD CONSTRAINT "taxa_cambio_moeda_fkey" FOREIGN KEY ("moeda") REFERENCES "moeda"("codigo_iso") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "projeto" ADD CONSTRAINT "projeto_organizacao_id_fkey" FOREIGN KEY ("organizacao_id") REFERENCES "organizacao"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "projeto" ADD CONSTRAINT "projeto_calendario_id_fkey" FOREIGN KEY ("calendario_id") REFERENCES "calendario"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "termo_abertura" ADD CONSTRAINT "termo_abertura_projeto_id_fkey" FOREIGN KEY ("projeto_id") REFERENCES "projeto"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "atividade" ADD CONSTRAINT "atividade_projeto_id_fkey" FOREIGN KEY ("projeto_id") REFERENCES "projeto"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "atividade" ADD CONSTRAINT "atividade_pai_id_fkey" FOREIGN KEY ("pai_id") REFERENCES "atividade"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "dependencia" ADD CONSTRAINT "dependencia_predecessora_id_fkey" FOREIGN KEY ("predecessora_id") REFERENCES "atividade"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "dependencia" ADD CONSTRAINT "dependencia_sucessora_id_fkey" FOREIGN KEY ("sucessora_id") REFERENCES "atividade"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "dicionario_eap" ADD CONSTRAINT "dicionario_eap_atividade_id_fkey" FOREIGN KEY ("atividade_id") REFERENCES "atividade"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "linha_custo" ADD CONSTRAINT "linha_custo_projeto_id_fkey" FOREIGN KEY ("projeto_id") REFERENCES "projeto"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "linha_custo" ADD CONSTRAINT "linha_custo_atividade_id_fkey" FOREIGN KEY ("atividade_id") REFERENCES "atividade"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "linha_base" ADD CONSTRAINT "linha_base_projeto_id_fkey" FOREIGN KEY ("projeto_id") REFERENCES "projeto"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "linha_base_item" ADD CONSTRAINT "linha_base_item_linha_base_id_fkey" FOREIGN KEY ("linha_base_id") REFERENCES "linha_base"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "linha_base_item" ADD CONSTRAINT "linha_base_item_atividade_id_fkey" FOREIGN KEY ("atividade_id") REFERENCES "atividade"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "distribuicao_mensal" ADD CONSTRAINT "distribuicao_mensal_linha_base_id_fkey" FOREIGN KEY ("linha_base_id") REFERENCES "linha_base"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "distribuicao_mensal" ADD CONSTRAINT "distribuicao_mensal_atividade_id_fkey" FOREIGN KEY ("atividade_id") REFERENCES "atividade"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "medicao_evm" ADD CONSTRAINT "medicao_evm_projeto_id_fkey" FOREIGN KEY ("projeto_id") REFERENCES "projeto"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "meta_indicador" ADD CONSTRAINT "meta_indicador_projeto_id_fkey" FOREIGN KEY ("projeto_id") REFERENCES "projeto"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "meta_indicador" ADD CONSTRAINT "meta_indicador_indicador_codigo_fkey" FOREIGN KEY ("indicador_codigo") REFERENCES "indicador"("codigo") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "alerta_enviado" ADD CONSTRAINT "alerta_enviado_projeto_id_fkey" FOREIGN KEY ("projeto_id") REFERENCES "projeto"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "importacao" ADD CONSTRAINT "importacao_projeto_id_fkey" FOREIGN KEY ("projeto_id") REFERENCES "projeto"("id") ON DELETE SET NULL ON UPDATE CASCADE;
