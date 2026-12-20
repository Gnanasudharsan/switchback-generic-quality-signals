#!/usr/bin/env bash
# Workload Identity Federation for the scheduled refresh workflow (.github/workflows/refresh.yml).
#
# Creates, in the BigQuery sandbox project (no billing; every resource here is free):
#   1. a custom role that can read dataset and table metadata only: no table data, no queries,
#      no changes (D-038 removed the earlier expiry-extension permissions);
#   2. a service account with that role;
#   3. a workload identity pool and an OIDC provider that only accepts GitHub Actions tokens
#      from this repository (by its immutable numeric id) running on refs/heads/main;
#   4. a binding that lets that provider act as the service account.
# No service-account key is ever created. Re-running the script is safe: each step skips
# anything that already exists.
#
# Usage: infra/wif/setup.sh   (as the project owner, with gcloud signed in)
set -euo pipefail

PROJECT_ID="switchback-sbx-12012012"
REPO="Gnanasudharsan/switchback-generic-quality-signals"
REPO_ID="1480057993"   # gh api repos/$REPO -q .id
POOL="github"
PROVIDER="switchback-repo"
SA_NAME="switchback-refresh"
ROLE_ID="switchbackKeepAlive"   # name kept from the first design (D-038); IDs cannot be renamed
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

gc() { gcloud --project "$PROJECT_ID" --quiet "$@"; }

echo "== APIs"
gc services enable iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com \
  cloudresourcemanager.googleapis.com

echo "== Custom role $ROLE_ID (metadata read only)"
PERMISSIONS="bigquery.datasets.get,bigquery.tables.list,bigquery.tables.get"
if gc iam roles describe "$ROLE_ID" >/dev/null 2>&1; then
  gc iam roles update "$ROLE_ID" --permissions "$PERMISSIONS" --title "Switchback refresh check" \
    --description "Read dataset and table metadata (expiry); no data, no changes." >/dev/null
else
  gc iam roles create "$ROLE_ID" --title "Switchback refresh check" \
    --description "Read dataset and table metadata (expiry); no data, no changes." \
    --permissions "$PERMISSIONS" --stage GA >/dev/null
fi

echo "== Service account $SA_EMAIL"
if ! gc iam service-accounts describe "$SA_EMAIL" >/dev/null 2>&1; then
  gc iam service-accounts create "$SA_NAME" --display-name "Switchback scheduled refresh"
fi
# A new service account takes a short while to become visible to IAM; retry the binding.
for attempt in 1 2 3 4 5 6; do
  if gc projects add-iam-policy-binding "$PROJECT_ID" --condition=None \
    --member "serviceAccount:${SA_EMAIL}" \
    --role "projects/${PROJECT_ID}/roles/${ROLE_ID}" >/dev/null; then
    break
  fi
  [ "$attempt" -eq 6 ] && exit 1
  echo "service account not visible yet; retrying in 20 s"
  sleep 20
done

echo "== Workload identity pool and provider"
if ! gc iam workload-identity-pools describe "$POOL" --location global >/dev/null 2>&1; then
  gc iam workload-identity-pools create "$POOL" --location global \
    --display-name "GitHub Actions"
fi
CONDITION="assertion.repository_id == '${REPO_ID}' && assertion.ref == 'refs/heads/main'"
if ! gc iam workload-identity-pools providers describe "$PROVIDER" --location global \
  --workload-identity-pool "$POOL" >/dev/null 2>&1; then
  gc iam workload-identity-pools providers create-oidc "$PROVIDER" --location global \
    --workload-identity-pool "$POOL" --display-name "switchback repo, main only" \
    --issuer-uri "https://token.actions.githubusercontent.com" \
    --attribute-mapping "google.subject=assertion.sub,attribute.repository_id=assertion.repository_id,attribute.ref=assertion.ref" \
    --attribute-condition "$CONDITION"
fi

PROJECT_NUMBER="$(gc projects describe "$PROJECT_ID" --format 'value(projectNumber)')"
POOL_NAME="projects/${PROJECT_NUMBER}/locations/global/workloadIdentityPools/${POOL}"
gc iam service-accounts add-iam-policy-binding "$SA_EMAIL" \
  --role roles/iam.workloadIdentityUser \
  --member "principalSet://iam.googleapis.com/${POOL_NAME}/attribute.repository_id/${REPO_ID}" >/dev/null

echo "== Values for the workflow (identifiers, not secrets)"
echo "WIF_PROVIDER=${POOL_NAME}/providers/${PROVIDER}"
echo "WIF_SERVICE_ACCOUNT=${SA_EMAIL}"
echo "Set them with: gh variable set WIF_PROVIDER --body ... ; gh variable set WIF_SERVICE_ACCOUNT --body ..."
