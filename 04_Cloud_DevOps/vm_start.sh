#!/usr/bin/env bash
# Runs ON THE AZURE VM as root (first boot via cloud-init, and on every redeploy).
#  1. gets a token for the VM's managed identity and reads the app secrets from Key Vault
#  2. writes 02_Backend/.env and 04_Cloud_DevOps/.env (both git-ignored, mode 600)
#  3. builds and starts the stack with docker compose, then waits for /health
# Log: /var/log/sportsphere-deploy.log
set -euo pipefail
set -a; . /etc/sportsphere/deploy.env; set +a
APP=/opt/sportsphere/app
cd "$APP"
echo "=== $(date -u +%FT%TZ) vm_start.sh on $(git rev-parse --abbrev-ref HEAD)@$(git rev-parse --short HEAD)"

git lfs pull   # ML model files (~420 MB); a no-op when already present

IMDS="http://169.254.169.254/metadata/identity/oauth2/token?api-version=2018-02-01&resource=https%3A%2F%2Fvault.azure.net"
kv_get() {  # prints the secret value, or nothing if it does not exist
  curl -s -H "Authorization: Bearer $TOKEN" \
    "https://${KEY_VAULT_NAME}.vault.azure.net/secrets/$1?api-version=7.4" | jq -r '.value // empty'
}
# The Key Vault access policy for this VM is added right after the VM is created, so retry for ~10 min.
for i in $(seq 1 40); do
  TOKEN="$(curl -s -H Metadata:true "$IMDS" | jq -r '.access_token // empty')"
  if [[ -n "$TOKEN" ]] && JWT_SECRET="$(kv_get jwt-secret)" && [[ -n "$JWT_SECRET" ]]; then break; fi
  echo "waiting for Key Vault access ($i/40)"; sleep 15
done
[[ -n "${JWT_SECRET:-}" ]] || { echo "ERROR: cannot read secrets from $KEY_VAULT_NAME"; exit 1; }

umask 077
cat > 02_Backend/.env <<EOF
JWT_SECRET=${JWT_SECRET}
JWT_EXPIRE_MINUTES=120
ORGANIZER_INVITE_CODE=$(kv_get organizer-invite-code)
MONGO_DB=sportsphere
FRONTEND_ORIGIN=https://${SITE_FQDN}
LLM_BASE_URL=$(kv_get llm-base-url)
LLM_API_KEY=$(kv_get llm-api-key)
LLM_MODEL=$(kv_get llm-model)
AZURE_STORAGE_ACCOUNT_URL=${AZURE_STORAGE_ACCOUNT_URL}
AZURE_STORAGE_CONTAINER=${AZURE_STORAGE_CONTAINER}
APPLICATIONINSIGHTS_CONNECTION_STRING=${APPLICATIONINSIGHTS_CONNECTION_STRING}
EOF
cat > 04_Cloud_DevOps/.env <<EOF
SITE_HOSTS="http://${SITE_FQDN}, https://${SITE_FQDN}"
EOF
chmod 600 02_Backend/.env 04_Cloud_DevOps/.env   # also when the files already existed
umask 022

docker compose -f 04_Cloud_DevOps/docker-compose.yml up -d --build --remove-orphans
docker image prune -f >/dev/null

for i in $(seq 1 60); do
  # Caddy only answers for the site name, so resolve it to this machine.
  if curl -fs --max-time 5 --resolve "${SITE_FQDN}:80:127.0.0.1" "http://${SITE_FQDN}/health" >/dev/null; then
    echo "=== $(date -u +%FT%TZ) healthy: http://${SITE_FQDN}"
    docker compose -f 04_Cloud_DevOps/docker-compose.yml ps
    # Make sure the ML service runs the real models, not its fallback mode.
    docker compose -f 04_Cloud_DevOps/docker-compose.yml exec -T backend python -c \
      "import urllib.request as u; print('ML service:', u.urlopen('http://ai:8002/health', timeout=30).read().decode())" || true
    exit 0
  fi
  sleep 10
done
echo "ERROR: site did not become healthy"; docker compose -f 04_Cloud_DevOps/docker-compose.yml ps
docker compose -f 04_Cloud_DevOps/docker-compose.yml logs --tail 40
exit 1
