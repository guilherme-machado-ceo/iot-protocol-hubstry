-- NAUTAM-DT-02: quadro experimental de mobilidade. Aditiva e não destrutiva:
-- só acrescenta uma coluna anulável; nenhum dado existente é alterado.
ALTER TABLE "LiveRun" ADD COLUMN "mobilityFrame" JSONB;
