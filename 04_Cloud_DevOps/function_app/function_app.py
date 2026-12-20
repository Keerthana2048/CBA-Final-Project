# Azure Functions (Python v2 model) looks for function_app.py. The function itself
# lives in ../upload_trigger.py; deploy_azure.sh copies it next to this file.
from upload_trigger import app  # noqa: F401
