#!/usr/bin/env bash
# Autorização única da prova de portabilidade. O mesmo arquivo roda uma vez em cada nuvem
# e reconhece onde está. Pode ser repetido sem efeito extra.
#
# AWS CloudShell: cria o papel nautam-portabilidade-leitura, que só consulta a tarefa em execução
#   e baixa a imagem. O papel de deploy da produção não é lido nem alterado.
# Google Cloud Shell, projeto pessoal hubstry-app: cria 1 repositório de imagens com limpeza automática,
#   1 serviço Cloud Run privado (0 a 1 instância), 2 contas de serviço e a confiança no workflow
#   portabilidade-gcp.yml. Nenhum recurso existente é alterado.
set -euo pipefail
REPO=guilherme-machado-ceo/iot-protocol-hubstry
SUJEITO="repo:$REPO:environment:production"

preparar_aws() {
  export AWS_PAGER="" AWS_DEFAULT_REGION=sa-east-1
  local conta=000185047928 papel=nautam-portabilidade-leitura emissor=token.actions.githubusercontent.com oidc confianca leitura extras decisoes
  [ "$(aws sts get-caller-identity --query Account --output text)" = "$conta" ] || { echo "PAROU: conta AWS inesperada"; exit 1; }
  oidc="arn:aws:iam::$conta:oidc-provider/$emissor"
  aws iam get-open-id-connect-provider --open-id-connect-provider-arn "$oidc" >/dev/null || { echo "PAROU: falta o provedor do GitHub na AWS"; exit 1; }
  confianca='{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Federated":"'$oidc'"},"Action":"sts:AssumeRoleWithWebIdentity",
    "Condition":{"StringEquals":{"'$emissor':aud":"sts.amazonaws.com","'$emissor':sub":"'$SUJEITO'"}}}]}'
  leitura='{"Version":"2012-10-17","Statement":[
    {"Effect":"Allow","Action":["ecs:ListTasks","ecs:DescribeTasks"],"Resource":"*","Condition":{"ArnEquals":{"ecs:cluster":"arn:aws:ecs:sa-east-1:'$conta':cluster/default"}}},
    {"Effect":"Allow","Action":"ecr:GetAuthorizationToken","Resource":"*"},
    {"Effect":"Allow","Action":["ecr:BatchGetImage","ecr:GetDownloadUrlForLayer"],"Resource":"arn:aws:ecr:sa-east-1:'$conta':repository/nautam/api"}]}'

  echo "AWS 1/2 Papel de leitura"
  if aws iam get-role --role-name "$papel" >/dev/null 2>&1; then
    aws iam update-assume-role-policy --role-name "$papel" --policy-document "$confianca"
  else
    aws iam create-role --role-name "$papel" --assume-role-policy-document "$confianca" \
      --description "Prova de portabilidade do Nautam: somente leitura" >/dev/null
  fi
  aws iam put-role-policy --role-name "$papel" --policy-name leitura --policy-document "$leitura"

  echo "AWS 2/2 Conferência: o papel não pode alterar a produção"
  extras="$(aws iam list-attached-role-policies --role-name "$papel" --query 'AttachedPolicies[].PolicyName' --output text)"
  [ -z "$extras" ] && [ "$(aws iam list-role-policies --role-name "$papel" --query 'PolicyNames[]' --output text)" = leitura ] || {
    echo "PAROU: o papel $papel tem permissões que não foram criadas aqui"; exit 1; }
  decisoes=$(aws iam simulate-custom-policy --policy-input-list "$leitura" --action-names ecs:UpdateService ecs:RunTask ecs:StopTask \
    ecs:RegisterTaskDefinition ecr:PutImage ecr:BatchDeleteImage iam:PassRole rds:ModifyDBInstance secretsmanager:GetSecretValue \
    --query 'EvaluationResults[].EvalDecision' --output text)
  [ -n "$decisoes" ] && ! grep -qw allowed <<< "$decisoes" || { echo "PAROU: há permissão de escrita no papel"; exit 1; }
  echo; echo "PRONTO NA AWS: papel de leitura criado e conferido."
}

preparar_gcp() {
  P=hubstry-app; N=631798606703; R=southamerica-east1; NOME=nautam-portabilidade; POOL=nautam-github
  DEPLOY="nautam-portab-deploy@$P.iam.gserviceaccount.com"
  RUNTIME="nautam-portab-runtime@$P.iam.gserviceaccount.com"
  G() { gcloud --project="$P" --quiet "$@"; }
  existe() { G "$@" >/dev/null 2>&1; }
  tentar() { for _ in 1 2 3 4 5 6; do "$@" >/dev/null 2>/tmp/portab-erro && return 0; sleep 10; done; cat /tmp/portab-erro >&2; return 1; }

  test "$(G projects describe "$P" --format='value(projectNumber)')" = "$N" || { echo "Projeto inesperado"; exit 1; }

  echo "1/5 APIs de identidade"
  G services enable sts.googleapis.com iamcredentials.googleapis.com run.googleapis.com artifactregistry.googleapis.com

  echo "2/5 Contas de serviço"
  existe iam service-accounts describe "$DEPLOY" || G iam service-accounts create nautam-portab-deploy --display-name="Nautam portabilidade: deploy"
  existe iam service-accounts describe "$RUNTIME" || G iam service-accounts create nautam-portab-runtime --display-name="Nautam portabilidade: execucao (sem permissoes)"

  echo "3/5 Confiança no GitHub (só o workflow portabilidade-gcp.yml, na main, por disparo manual, no ambiente production)"
  MAPA="google.subject=assertion.sub,attribute.ref=assertion.ref,attribute.workflow_ref=assertion.workflow_ref,attribute.event_name=assertion.event_name"
  REGRA="assertion.sub == '$SUJEITO' && assertion.ref == 'refs/heads/main' && assertion.workflow_ref == '$REPO/.github/workflows/portabilidade-gcp.yml@refs/heads/main' && assertion.event_name == 'workflow_dispatch'"
  existe iam workload-identity-pools describe "$POOL" --location=global || G iam workload-identity-pools create "$POOL" --location=global --display-name="Nautam GitHub"
  if existe iam workload-identity-pools providers describe github --workload-identity-pool="$POOL" --location=global; then ACAO=update-oidc; else ACAO=create-oidc; fi
  tentar G iam workload-identity-pools providers "$ACAO" github --workload-identity-pool="$POOL" --location=global \
    --issuer-uri=https://token.actions.githubusercontent.com --attribute-mapping="$MAPA" --attribute-condition="$REGRA"
  test "$(G iam workload-identity-pools providers describe github --workload-identity-pool="$POOL" --location=global --format='value(attributeCondition)')" = "$REGRA" || {
    echo "PAROU: a regra de confiança não ficou como o esperado"; exit 1; }
  tentar G iam service-accounts add-iam-policy-binding "$DEPLOY" --role=roles/iam.workloadIdentityUser \
    --member="principal://iam.googleapis.com/projects/$N/locations/global/workloadIdentityPools/$POOL/subject/$SUJEITO"
  tentar G iam service-accounts add-iam-policy-binding "$RUNTIME" --role=roles/iam.serviceAccountUser --member="serviceAccount:$DEPLOY"

  echo "4/5 Repositório de imagens"
  existe artifacts repositories describe "$NOME" --location="$R" || \
    G artifacts repositories create "$NOME" --location="$R" --repository-format=docker --description="Prova de portabilidade AWS-GCP"
  tentar G artifacts repositories add-iam-policy-binding "$NOME" --location="$R" --role=roles/artifactregistry.writer --member="serviceAccount:$DEPLOY"

  # Retenção: apaga o que passar de 7 dias, mas sempre guarda as 3 versões mais novas de cada imagem.
  LIMPEZA=$(mktemp)
  cat > "$LIMPEZA" <<'JSON'
[{"name":"apagar-antigas","action":{"type":"Delete"},"condition":{"tagState":"any","olderThan":"7d"}},
 {"name":"guardar-api","action":{"type":"Keep"},"mostRecentVersions":{"packageNamePrefixes":["api"],"keepCount":3}},
 {"name":"guardar-banco","action":{"type":"Keep"},"mostRecentVersions":{"packageNamePrefixes":["banco-demo"],"keepCount":3}}]
JSON
  G artifacts repositories set-cleanup-policies "$NOME" --location="$R" --policy="$LIMPEZA" --no-dry-run >/dev/null
  rm -f "$LIMPEZA"

  echo "5/5 Serviço Cloud Run privado (imagem provisória do Google)"
  existe run services describe "$NOME" --region="$R" || \
    G run deploy "$NOME" --region="$R" --image=us-docker.pkg.dev/cloudrun/container/hello \
      --no-allow-unauthenticated --min-instances=0 --max-instances=1 --service-account="$RUNTIME"
  for papel in roles/run.developer roles/run.invoker; do
    tentar G run services add-iam-policy-binding "$NOME" --region="$R" --role="$papel" --member="serviceAccount:$DEPLOY"
  done
  echo; echo "PRONTO NO GOOGLE CLOUD: autorização concluída."
}

if command -v gcloud >/dev/null; then preparar_gcp
elif command -v aws >/dev/null; then preparar_aws
else echo "Rode no AWS CloudShell ou no Google Cloud Shell."; exit 1; fi
