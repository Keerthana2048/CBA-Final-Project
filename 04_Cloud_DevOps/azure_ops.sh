#!/usr/bin/env bash
# Day-to-day operations for the Azure deployment. Run in Azure Cloud Shell after deploy_azure.sh.
#   bash 04_Cloud_DevOps/azure_ops.sh status     containers + last deploy log lines on the VM
#   bash 04_Cloud_DevOps/azure_ops.sh logs       last 60 lines of every container
#   bash 04_Cloud_DevOps/azure_ops.sh redeploy   git pull the branch on the VM and rebuild (after teammates push)
#   bash 04_Cloud_DevOps/azure_ops.sh stop       deallocate the VM (stops compute billing; the URL goes down)
#   bash 04_Cloud_DevOps/azure_ops.sh start      start it again (the app comes back by itself)
#   bash 04_Cloud_DevOps/azure_ops.sh teardown   delete EVERYTHING (resource group + purge the Key Vault)
set -euo pipefail
CONF="$HOME/.sportsphere-azure.env"
[[ -f "$CONF" ]] && . "$CONF"
RG="${RG:-rg-sportsphere}"; VM="${VM:-vm-sportsphere}"; BRANCH="${BRANCH:-student4/azure-cloud-devops}"
COMPOSE="docker compose -f 04_Cloud_DevOps/docker-compose.yml"

on_vm() {  # run a script on the VM through the Azure agent (no SSH needed) and print its output
  az vm run-command invoke -g "$RG" -n "$VM" --command-id RunShellScript --scripts "$1" \
    --query "value[0].message" -o tsv
}

case "${1:-status}" in
  status)
    az vm get-instance-view -g "$RG" -n "$VM" --query "instanceView.statuses[1].displayStatus" -o tsv
    on_vm "cd /opt/sportsphere/app && $COMPOSE ps; echo; tail -n 15 /var/log/sportsphere-deploy.log; echo; cloud-init status" ;;
  logs)
    on_vm "cd /opt/sportsphere/app && $COMPOSE logs --tail 60 --no-color" ;;
  redeploy)
    on_vm "cd /opt/sportsphere/app && git fetch -q origin '$BRANCH' && git checkout -q '$BRANCH' && git reset -q --hard 'origin/$BRANCH' \
           && bash 04_Cloud_DevOps/vm_start.sh >> /var/log/sportsphere-deploy.log 2>&1; tail -n 25 /var/log/sportsphere-deploy.log" ;;
  stop)
    az vm deallocate -g "$RG" -n "$VM" && echo "VM deallocated (no compute charges). Start again with: azure_ops.sh start" ;;
  start)
    az vm start -g "$RG" -n "$VM" && echo "VM started; containers restart automatically (allow ~1-2 minutes)." ;;
  teardown)
    read -rp "Delete resource group '$RG' and everything in it? Type the name to confirm: " ans
    [[ "$ans" == "$RG" ]] || { echo "Cancelled."; exit 1; }
    az group delete -n "$RG" --yes
    [[ -n "${KV:-}" ]] && az keyvault purge -n "$KV" 2>/dev/null || true
    rm -f "$CONF"; echo "Deleted." ;;
  *) sed -n '2,9p' "$0"; exit 1 ;;
esac
