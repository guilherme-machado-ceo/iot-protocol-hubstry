<!-- markdownlint-disable MD013 -- o comando \copy do psql não aceita quebra de linha -->

# Migração de proveniência: conferência e recuperação

Vale para `20261226120000_live_proveniencia`, que cria a chave estrangeira entre
a leitura (`LiveObservation.firstRunId`) e a execução que a gravou (`LiveRun.id`).

## O que muda nos dados

- Nenhuma leitura é apagada, e nenhum outro campo muda.
- Referências órfãs, que apontam para uma execução inexistente, passam a nulas.
- **Remover a chave estrangeira depois não devolve esses valores.** Eles só voltam
  de uma cópia anterior à migração.

## Antes do deploy

Conte as referências órfãs. Se o resultado for zero, a migração não altera dado
algum e basta remover a chave estrangeira para desfazê-la.

```sql
SELECT count(*) FROM "LiveObservation" o
WHERE o."firstRunId" IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM "LiveRun" r WHERE r.id = o."firstRunId");
```

O fluxo de deploy, no modo `auto`, tira um snapshot do banco sozinho, porque a
migração contém `UPDATE`. Não use o modo `nunca` neste deploy.

## Recuperação

1. Restaure o snapshot em uma instância temporária, sem tocar na produção. Ela é
   cobrada enquanto existir.
2. Exporte dela os pares de identificadores:

   ```sql
   \copy (SELECT id, "firstRunId" FROM "LiveObservation" WHERE "firstRunId" IS NOT NULL) TO 'antes.csv' CSV
   ```

3. Na produção, numa só transação, retire a chave e devolva os valores:

   ```sql
   BEGIN;
   ALTER TABLE "LiveObservation" DROP CONSTRAINT "LiveObservation_firstRunId_fkey";
   CREATE TEMP TABLE copia (id int PRIMARY KEY, run int NOT NULL);
   \copy copia FROM 'antes.csv' CSV
   UPDATE "LiveObservation" o SET "firstRunId" = c.run
   FROM copia c WHERE c.id = o.id AND o."firstRunId" IS DISTINCT FROM c.run;
   COMMIT;
   ```

4. Apague a instância temporária e registre uma nova migração que retire a chave,
   para o esquema do repositório voltar a bater com o banco.

Leituras gravadas depois da migração são preservadas.

## Teste

`server/tests/integracao/testar-migracao-proveniencia.sh` executa a migração e a
recuperação num banco descartável com 2.000 leituras: 1.800 referências válidas,
150 órfãs e 50 nulas. Roda na integração contínua, em cada mudança da API.
