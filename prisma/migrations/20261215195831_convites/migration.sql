-- CreateTable
CREATE TABLE "convite" (
    "id" UUID NOT NULL,
    "organizacao_id" UUID NOT NULL,
    "email" TEXT NOT NULL,
    "papel_org" "papel_org" NOT NULL DEFAULT 'MEMBRO',
    "token_hash" TEXT NOT NULL,
    "expira_em" TIMESTAMP(3) NOT NULL,
    "aceite_em" TIMESTAMP(3),
    "revogado_em" TIMESTAMP(3),
    "criado_por_id" UUID NOT NULL,
    "criado_em" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "convite_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE UNIQUE INDEX "convite_token_hash_key" ON "convite"("token_hash");

-- CreateIndex
CREATE INDEX "convite_organizacao_id_idx" ON "convite"("organizacao_id");

-- AddForeignKey
ALTER TABLE "convite" ADD CONSTRAINT "convite_organizacao_id_fkey" FOREIGN KEY ("organizacao_id") REFERENCES "organizacao"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "convite" ADD CONSTRAINT "convite_criado_por_id_fkey" FOREIGN KEY ("criado_por_id") REFERENCES "utilizador"("id") ON DELETE RESTRICT ON UPDATE CASCADE;
