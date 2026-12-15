-- CreateEnum
CREATE TYPE "tipo_coluna" AS ENUM ('TEXTO', 'NUMERO', 'DATA', 'LISTA');

-- AlterTable
ALTER TABLE "atividade" ADD COLUMN     "extras" JSONB NOT NULL DEFAULT '{}';

-- CreateTable
CREATE TABLE "coluna_cronograma" (
    "id" UUID NOT NULL,
    "projeto_id" UUID NOT NULL,
    "nome" TEXT NOT NULL,
    "tipo" "tipo_coluna" NOT NULL DEFAULT 'TEXTO',
    "opcoes" TEXT[] DEFAULT ARRAY[]::TEXT[],
    "ordem" INTEGER NOT NULL,
    "criado_em" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "coluna_cronograma_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE INDEX "coluna_cronograma_projeto_id_idx" ON "coluna_cronograma"("projeto_id");

-- AddForeignKey
ALTER TABLE "coluna_cronograma" ADD CONSTRAINT "coluna_cronograma_projeto_id_fkey" FOREIGN KEY ("projeto_id") REFERENCES "projeto"("id") ON DELETE CASCADE ON UPDATE CASCADE;
