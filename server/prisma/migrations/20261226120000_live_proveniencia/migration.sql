-- Proveniência das leituras: firstRunId passa a apontar para uma execução que existe.
-- Referências órfãs, se houver, ficam nulas; nenhuma leitura é apagada.
UPDATE "LiveObservation" o SET "firstRunId" = NULL
WHERE o."firstRunId" IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM "LiveRun" r WHERE r."id" = o."firstRunId");

-- AddForeignKey
ALTER TABLE "LiveObservation" ADD CONSTRAINT "LiveObservation_firstRunId_fkey" FOREIGN KEY ("firstRunId") REFERENCES "LiveRun"("id") ON DELETE SET NULL ON UPDATE CASCADE;
