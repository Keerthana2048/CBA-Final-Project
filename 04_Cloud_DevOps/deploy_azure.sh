#!/usr/bin/env bash
# =============================================================================
# SportSphere AI - one-command Azure deployment (Student 4: Cloud & DevOps)
#
# Run in Azure Cloud Shell (Bash) - https://shell.azure.com - nothing to install:
#   git clone -b student4/azure-cloud-devops https://github.com/Keerthana2048/CBA-Final-Project.git
#   cd CBA-Final-Project && bash 04_Cloud_DevOps/deploy_azure.sh
#
# It asks for LLM_API_KEY and ORGANIZER_INVITE_CODE (or reads them from the
# environment), then creates, in one resource group:
#   Storage account + private container "sportsphere"   (AWS S3)
#   Log Analytics + Application Insights                (AWS CloudWatch)
#   Key Vault holding the app secrets                   (AWS Secrets Manager)
#   Ubuntu VM running the Docker stack + public DNS     (AWS EC2)
#   Managed identities + container-scoped RBAC          (AWS IAM roles)
#   Function App (Flex Consumption) + Event Grid         (AWS Lambda + S3 trigger)
#   Availability test on /health                        (CloudWatch Synthetics)
# Safe to re-run: existing resources are reused, secrets are kept unless you pass new ones.
#
# Optional overrides (export before running):
#   LOCATION=centralindia RG=rg-sportsphere VM_SIZE=Standard_B2s BRANCH=student4/azure-cloud-devops
#   REPO_URL=... LLM_BASE_URL=... LLM_MODEL=... ALERT_EMAIL=you@example.com SKIP_FUNCTION=1
# =============================================================================
set -euo pipefail

LOCATION="${LOCATION:-centralindia}"
RG="${RG:-rg-sportsphere}"
VM_SIZE="${VM_SIZE:-Standard_B2s}"
REPO_URL="${REPO_URL:-https://github.com/Keerthana2048/CBA-Final-Project.git}"
BRANCH="${BRANCH:-student4/azure-cloud-devops}"
LLM_BASE_URL="${LLM_BASE_URL:-https://api.openai.com/v1}"
LLM_MODEL="${LLM_MODEL:-gpt-4o-mini}"
CONTAINER="sportsphere"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

say()  { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33mWARN: %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31mERROR: %s\033[0m\n' "$*"; exit 1; }

command -v az >/dev/null || die "Azure CLI not found. Run this in Azure Cloud Shell (https://shell.azure.com)."
az account show >/dev/null 2>&1 || die "Not logged in. Run: az login"
az config set extension.use_dynamic_install=yes_without_prompt core.only_show_errors=true >/dev/null

SUB_ID="$(az account show --query id -o tsv)"
# Short, stable suffix so names are globally unique but identical on every re-run.
SUFFIX="$(printf '%s' "$SUB_ID$RG" | sha1sum | cut -c1-6)"
ST="stsportsphere${SUFFIX}"
KV="kv-sportsphere-${SUFFIX}"
LAW="law-sportsphere"
APPI="appi-sportsphere"
VM="vm-sportsphere"
DNS_LABEL="sportsphere-${SUFFIX}"
FUNC="func-sportsphere-${SUFFIX}"
FQDN="${DNS_LABEL}.${LOCATION}.cloudapp.azure.com"

echo "Subscription : $(az account show --query name -o tsv) ($SUB_ID)"
echo "Region       : $LOCATION     Resource group: $RG"
echo "Repo/branch  : $REPO_URL @ $BRANCH"
echo "Live URL     : http://$FQDN  (https once the certificate is issued)"

# ---------------------------------------------------------------- secrets ----
if [[ -z "${ORGANIZER_INVITE_CODE:-}" ]]; then
  read -rp "ORGANIZER_INVITE_CODE (code organizers type when registering; Enter = keep existing): " ORGANIZER_INVITE_CODE
fi
if [[ -z "${LLM_API_KEY:-}" ]]; then
  read -rsp "LLM_API_KEY (hidden; Enter = keep existing / none): " LLM_API_KEY; echo
fi

# ------------------------------------------------------------- providers ----
say "Registering resource providers (first run only takes a minute)"
for ns in Microsoft.Compute Microsoft.Network Microsoft.Storage Microsoft.KeyVault Microsoft.Web \
          Microsoft.Insights Microsoft.OperationalInsights Microsoft.EventGrid Microsoft.ManagedIdentity; do
  az provider register --namespace "$ns" --wait >/dev/null
done

say "Resource group $RG"
az group create -n "$RG" -l "$LOCATION" -o none

# --------------------------------------------------------------- storage ----
say "Storage account $ST + private container '$CONTAINER'  (S3 equivalent)"
if ! az storage account show -n "$ST" -g "$RG" >/dev/null 2>&1; then
  az storage account create -n "$ST" -g "$RG" -l "$LOCATION" --sku Standard_LRS --kind StorageV2 \
    --min-tls-version TLS1_2 --allow-blob-public-access false --https-only true -o none
fi
az storage container-rm create --storage-account "$ST" -g "$RG" -n "$CONTAINER" -o none 2>/dev/null || true
ST_ID="$(az storage account show -n "$ST" -g "$RG" --query id -o tsv)"
ST_URL="https://${ST}.blob.core.windows.net"
CONTAINER_SCOPE="${ST_ID}/blobServices/default/containers/${CONTAINER}"

# ------------------------------------------------------------ monitoring ----
say "Log Analytics + Application Insights  (CloudWatch equivalent)"
az monitor log-analytics workspace create -g "$RG" -n "$LAW" -l "$LOCATION" -o none
LAW_ID="$(az monitor log-analytics workspace show -g "$RG" -n "$LAW" --query id -o tsv)"
if ! az monitor app-insights component show -g "$RG" --app "$APPI" >/dev/null 2>&1; then
  az monitor app-insights component create -g "$RG" --app "$APPI" -l "$LOCATION" \
    --workspace "$LAW_ID" --application-type web -o none
fi
APPI_CONN="$(az monitor app-insights component show -g "$RG" --app "$APPI" --query connectionString -o tsv)"
APPI_ID="$(az monitor app-insights component show -g "$RG" --app "$APPI" --query id -o tsv)"

# ------------------------------------------------------------- key vault ----
say "Key Vault $KV  (secrets never stored in Git or on the command line of the VM)"
if ! az keyvault show -n "$KV" >/dev/null 2>&1; then
  if [[ -n "$(az keyvault list-deleted --query "[?name=='$KV'].name" -o tsv 2>/dev/null)" ]]; then
    az keyvault recover -n "$KV" -o none
  else
    az keyvault create -n "$KV" -g "$RG" -l "$LOCATION" --enable-rbac-authorization false -o none
  fi
fi
ME="$(az ad signed-in-user show --query id -o tsv 2>/dev/null || true)"
[[ -n "$ME" ]] && az keyvault set-policy -n "$KV" --object-id "$ME" --secret-permissions get list set delete -o none
set_secret() { az keyvault secret set --vault-name "$KV" -n "$1" --value "$2" -o none; }
has_secret() { az keyvault secret show --vault-name "$KV" -n "$1" >/dev/null 2>&1; }
has_secret jwt-secret || set_secret jwt-secret "$(openssl rand -base64 48 | tr -d '\n=+/')"
if [[ -n "${ORGANIZER_INVITE_CODE:-}" ]]; then set_secret organizer-invite-code "$ORGANIZER_INVITE_CODE"
elif ! has_secret organizer-invite-code; then
  ORGANIZER_INVITE_CODE="$(openssl rand -hex 4)"; set_secret organizer-invite-code "$ORGANIZER_INVITE_CODE"
  warn "No invite code given; generated one: $ORGANIZER_INVITE_CODE"
fi
[[ -n "${LLM_API_KEY:-}" ]] && set_secret llm-api-key "$LLM_API_KEY"
has_secret llm-api-key || warn "No LLM_API_KEY stored: AI chat/reports will use the data-only fallback."
set_secret llm-base-url "$LLM_BASE_URL"
set_secret llm-model "$LLM_MODEL"

# -------------------------------------------------------------------- VM ----
say "Virtual machine $VM ($VM_SIZE, Ubuntu 24.04) with public name $FQDN  (EC2 equivalent)"
CLOUD_INIT="$(mktemp)"
q() { printf "'%s'" "${1//\'/\'\\\'\'}"; }   # single-quote a value for the env file
cat > "$CLOUD_INIT" <<EOF
#cloud-config
package_update: true
packages: [git, git-lfs, jq, curl, ca-certificates]
write_files:
  - path: /etc/sportsphere/deploy.env
    permissions: "0600"
    content: |
      REPO_URL=$(q "$REPO_URL")
      BRANCH=$(q "$BRANCH")
      KEY_VAULT_NAME=$(q "$KV")
      SITE_FQDN=$(q "$FQDN")
      AZURE_STORAGE_ACCOUNT_URL=$(q "$ST_URL")
      AZURE_STORAGE_CONTAINER=$(q "$CONTAINER")
      APPLICATIONINSIGHTS_CONNECTION_STRING=$(q "$APPI_CONN")
  - path: /etc/docker/daemon.json
    content: |
      {"log-driver": "json-file", "log-opts": {"max-size": "10m", "max-file": "3"}}
runcmd:
  - [bash, -c, "test -f /swapfile || (fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile && echo '/swapfile none swap sw 0 0' >> /etc/fstab)"]
  - [bash, -c, "curl -fsSL https://get.docker.com | sh"]
  - [bash, -c, "git lfs install --system"]
  - [bash, -c, "set -a; . /etc/sportsphere/deploy.env; test -d /opt/sportsphere/app || git clone --branch \"\$BRANCH\" \"\$REPO_URL\" /opt/sportsphere/app"]
  - [bash, -c, "bash /opt/sportsphere/app/04_Cloud_DevOps/vm_start.sh >> /var/log/sportsphere-deploy.log 2>&1"]
EOF

NEW_VM=0
if ! az vm show -g "$RG" -n "$VM" >/dev/null 2>&1; then
  NEW_VM=1
  az vm create -g "$RG" -n "$VM" -l "$LOCATION" --image Ubuntu2404 --size "$VM_SIZE" \
    --admin-username azureuser --generate-ssh-keys --authentication-type ssh \
    --public-ip-sku Standard --public-ip-address-dns-name "$DNS_LABEL" \
    --os-disk-size-gb 64 --storage-sku StandardSSD_LRS --assign-identity --custom-data "$CLOUD_INIT" -o none \
    || die "VM creation failed. If the error mentions the size or the region, re-run with e.g. VM_SIZE=Standard_B2ms or LOCATION=southindia (student subscriptions allow only some regions)."
  az vm open-port -g "$RG" -n "$VM" --port 80 --priority 1010 -o none
  az vm open-port -g "$RG" -n "$VM" --port 443 --priority 1020 -o none
fi
rm -f "$CLOUD_INIT"
VM_PRINCIPAL="$(az vm show -g "$RG" -n "$VM" --query identity.principalId -o tsv)"

say "Least-privilege access for the VM's managed identity  (IAM equivalent)"
az keyvault set-policy -n "$KV" --object-id "$VM_PRINCIPAL" --secret-permissions get list -o none
az role assignment create --assignee-object-id "$VM_PRINCIPAL" --assignee-principal-type ServicePrincipal \
  --role "Storage Blob Data Contributor" --scope "$CONTAINER_SCOPE" -o none 2>/dev/null || true
echo "VM identity: read secrets in $KV; read/write blobs only in container '$CONTAINER'."

# -------------------------------------------------------------- function ----
deploy_function() {
  say "Function App $FUNC + Event Grid trigger on raw/*.csv  (Lambda + S3 trigger equivalent)"
  local flex_locs func_loc
  flex_locs="$(az functionapp list-flexconsumption-locations --query "[].name" -o tsv 2>/dev/null | tr 'A-Z' 'a-z' | tr -d ' ')"
  func_loc=""
  for l in "$LOCATION" southindia southeastasia eastasia eastus; do
    if grep -qx "$l" <<<"$flex_locs"; then func_loc="$l"; break; fi
  done
  [[ -n "$func_loc" ]] || { warn "Flex Consumption is not offered in these regions for this subscription."; return 1; }
  [[ "$func_loc" != "$LOCATION" ]] && echo "(Flex Consumption not in $LOCATION; using $func_loc)"

  if ! az functionapp show -g "$RG" -n "$FUNC" >/dev/null 2>&1; then
    az functionapp create -g "$RG" -n "$FUNC" --storage-account "$ST" --flexconsumption-location "$func_loc" \
      --runtime python --runtime-version 3.12 -o none
  fi
  az functionapp identity assign -g "$RG" -n "$FUNC" -o none
  local func_principal
  func_principal="$(az functionapp identity show -g "$RG" -n "$FUNC" --query principalId -o tsv)"
  az role assignment create --assignee-object-id "$func_principal" --assignee-principal-type ServicePrincipal \
    --role "Storage Blob Data Contributor" --scope "$CONTAINER_SCOPE" -o none 2>/dev/null || true
  az functionapp config appsettings set -g "$RG" -n "$FUNC" -o none --settings \
    "SPORTSPHERE_STORAGE_ACCOUNT_URL=$ST_URL" "APPLICATIONINSIGHTS_CONNECTION_STRING=$APPI_CONN"

  local pkg zipf
  pkg="$(mktemp -d)"; zipf="$(mktemp -u).zip"
  cp "$HERE"/function_app/function_app.py "$HERE"/function_app/host.json "$HERE"/function_app/requirements.txt "$pkg"/
  cp "$HERE"/upload_trigger.py "$pkg"/
  (cd "$pkg" && python3 -m zipfile -c "$zipf" function_app.py host.json requirements.txt upload_trigger.py)
  az functionapp deployment source config-zip -g "$RG" -n "$FUNC" --src "$zipf" --build-remote true -o none
  rm -rf "$pkg" "$zipf"

  local func_id
  func_id="$(az functionapp show -g "$RG" -n "$FUNC" --query id -o tsv)/functions/validate_csv_upload"
  for _ in $(seq 1 12); do   # the function needs a moment to be indexed after deployment
    if az eventgrid event-subscription create --name csv-uploads --source-resource-id "$ST_ID" \
         --endpoint-type azurefunction --endpoint "$func_id" \
         --included-event-types Microsoft.Storage.BlobCreated \
         --subject-begins-with "/blobServices/default/containers/${CONTAINER}/blobs/raw/" \
         --subject-ends-with ".csv" -o none 2>/dev/null; then
      echo "Event Grid subscription 'csv-uploads' -> $FUNC/validate_csv_upload"; return 0
    fi
    sleep 20
  done
  warn "Could not create the Event Grid subscription yet; re-run this script in a few minutes."
  return 1
}
if [[ "${SKIP_FUNCTION:-0}" != "1" ]]; then
  deploy_function || warn "Function step incomplete (the website still works). Re-run later, or SKIP_FUNCTION=1."
fi

# ----------------------------------------------------- availability test ----
say "Availability test: /health every 5 minutes from 3 regions"
web_test() { az monitor app-insights web-test create -g "$RG" -n "sportsphere-health" -l "$LOCATION" \
  --defined-web-test-name "sportsphere-health" --synthetic-monitor-id "sportsphere-health" \
  --web-test-kind standard --enabled true --frequency 300 --timeout 30 --retry-enabled true \
  --http-verb GET --request-url "http://$FQDN/health" --expected-status-code 200 \
  --locations Id="apac-sg-sin-azr" --locations Id="apac-hk-hkn-azr" --locations Id="emea-nl-ams-azr" \
  --tags "hidden-link:$APPI_ID=Resource" -o none; }
web_test 2>/dev/null || { sleep 60; web_test; } || warn "Availability test not created (optional)."

if [[ -n "${ALERT_EMAIL:-}" ]]; then
  say "Email alert to $ALERT_EMAIL when the site is down"
  az monitor action-group create -g "$RG" -n ag-sportsphere --short-name sprtsphr \
    --action email owner "$ALERT_EMAIL" -o none || true
  az monitor metrics alert create -g "$RG" -n "sportsphere-down" --scopes "$APPI_ID" \
    --condition "avg availabilityResults/availabilityPercentage < 100" --window-size 15m --evaluation-frequency 5m \
    --action ag-sportsphere --description "SportSphere /health failing" -o none || warn "Alert not created."
fi

# ------------------------------------------------------- start / wait -------
if [[ "$NEW_VM" == "0" ]]; then
  say "VM already existed: pulling $BRANCH and rebuilding on the VM"
  bash "$HERE/azure_ops.sh" redeploy
fi

say "Waiting for http://$FQDN/health (first boot builds the containers: about 10-15 minutes)"
for _ in $(seq 1 90); do
  if curl -fs --max-time 5 "http://$FQDN/health" >/dev/null; then OK=1; break; fi
  printf '.'; sleep 20
done
echo

cat > "$HOME/.sportsphere-azure.env" <<EOF
RG=$RG
VM=$VM
KV=$KV
ST=$ST
FUNC=$FUNC
APPI=$APPI
FQDN=$FQDN
BRANCH=$BRANCH
EOF

if [[ "${OK:-0}" == "1" ]]; then
  say "DONE - SportSphere AI is live"
else
  warn "Not answering yet. Check progress with:  bash 04_Cloud_DevOps/azure_ops.sh logs"
fi
cat <<EOF
  Website      : http://$FQDN        (try https://$FQDN after a few minutes)
  API docs     : http://$FQDN/docs
  Cloud health : http://$FQDN/health/cloud
  Smoke test   : python3 04_Cloud_DevOps/smoke_test.py http://$FQDN <ORGANIZER_INVITE_CODE>
  Monitoring   : Portal > $RG > $APPI > Live metrics / Logs / Availability
  Storage      : Portal > $RG > $ST > Containers > $CONTAINER
  Day-to-day   : bash 04_Cloud_DevOps/azure_ops.sh status|logs|redeploy|stop|start|teardown
EOF
