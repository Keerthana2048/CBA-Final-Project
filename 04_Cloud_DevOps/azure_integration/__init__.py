"""Azure add-ons for the Student 2 backend (Student 4, Cloud & DevOps).

Plugs Azure Blob Storage (in place of S3) and Azure Monitor / Application
Insights (in place of CloudWatch) into the unchanged 02_Backend app.
Entry point: ``uvicorn azure_integration.cloud_entry:app``.
"""
