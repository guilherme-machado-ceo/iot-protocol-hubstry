#!/usr/bin/env bash
# Autorização única da prova de portabilidade, no projeto pessoal hubstry-app.
# Rodar uma vez no Cloud Shell da conta dona do projeto. Pode ser repetido sem efeito extra.
#
# Cria: 1 repositório de imagens, 1 serviço Cloud Run privado (0 a 1 instância),
# 2 contas de serviço e a confiança no GitHub Actions deste repositório (sem chave estática).
# Não altera nenhum recurso existente: as permissões valem só para os recursos criados aqui.
set -euo pipefail
P=hubstry-app; N=631798606703; R=southamerica-east1; NOME=nautam-portabilidade
POOL=nautam-github; REPO=guilherme-machado-ceo/iot-protocol-hubstry
SUJEITO="repo:$REPO:environment:production"
DEPLOY="nautam-portab-deploy@$P.iam.gserviceaccount.com"
RUNTIME="nautam-portab-runtime@$P.iam.gserviceaccount.com"
G() { gcloud --project="$P" --quiet "$@"; }
existe() { G "$@" >/dev/null 2>&1; }
tentar() { for i in 1 2 3 4 5 6; do "$@" >/dev/null 2>/tmp/portab-erro && return 0; sleep 10; done; cat /tmp/portab-erro >&2; return 1; }

test "$(G projects describe "$P" --format='value(projectNumber)')" = "$N" || { echo "Projeto inesperado"; exit 1; }

echo "1/5 APIs de identidade"
G services enable sts.googleapis.com iamcredentials.googleapis.com run.googleapis.com artifactregistry.googleapis.com

echo "2/5 Contas de serviço"
existe iam service-accounts describe "$DEPLOY" || G iam service-accounts create nautam-portab-deploy --display-name="Nautam portabilidade: deploy"
existe iam service-accounts describe "$RUNTIME" || G iam service-accounts create nautam-portab-runtime --display-name="Nautam portabilidade: execucao (sem permissoes)"

echo "3/5 Confiança no GitHub (só o ambiente production deste repositório)"
existe iam workload-identity-pools describe "$POOL" --location=global || G iam workload-identity-pools create "$POOL" --location=global --display-name="Nautam GitHub"
existe iam workload-identity-pools providers describe github --workload-identity-pool="$POOL" --location=global || \
  G iam workload-identity-pools providers create-oidc github --workload-identity-pool="$POOL" --location=global \
    --issuer-uri=https://token.actions.githubusercontent.com \
    --attribute-mapping=google.subject=assertion.sub \
    --attribute-condition="assertion.sub == '$SUJEITO' && assertion.ref == 'refs/heads/main'"
tentar G iam service-accounts add-iam-policy-binding "$DEPLOY" --role=roles/iam.workloadIdentityUser \
  --member="principal://iam.googleapis.com/projects/$N/locations/global/workloadIdentityPools/$POOL/subject/$SUJEITO"
tentar G iam service-accounts add-iam-policy-binding "$RUNTIME" --role=roles/iam.serviceAccountUser --member="serviceAccount:$DEPLOY"

echo "4/5 Repositório de imagens"
existe artifacts repositories describe "$NOME" --location="$R" || \
  G artifacts repositories create "$NOME" --location="$R" --repository-format=docker --description="Prova de portabilidade AWS-GCP"
tentar G artifacts repositories add-iam-policy-binding "$NOME" --location="$R" --role=roles/artifactregistry.writer --member="serviceAccount:$DEPLOY"

echo "5/5 Serviço Cloud Run privado (imagem provisória do Google)"
existe run services describe "$NOME" --region="$R" || \
  G run deploy "$NOME" --region="$R" --image=us-docker.pkg.dev/cloudrun/container/hello \
    --no-allow-unauthenticated --min-instances=0 --max-instances=1 --service-account="$RUNTIME"
for papel in roles/run.developer roles/run.invoker; do
  tentar G run services add-iam-policy-binding "$NOME" --region="$R" --role="$papel" --member="serviceAccount:$DEPLOY"
done
echo; echo "PRONTO: autorização da prova de portabilidade concluída."
