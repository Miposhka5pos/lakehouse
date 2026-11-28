# Lakehouse deployment tools

PowerShell helpers for the complete Lakehouse environment.

Run from the repository root:

```powershell
.\tools\deployment\up.ps1
.\tools\deployment\status.ps1
.\tools\deployment\logs.ps1
.\tools\deployment\logs.ps1 airflow-scheduler
.\tools\deployment\down.ps1
```

All commands use `platform/deployment/docker-compose.yml`, which includes the Airflow and Hadoop Compose files.

The scripts validate the Compose configuration before starting services. Docker Compose creates named volumes when needed. The down script removes containers and project networks only; it does not use `down -v` and preserves persistent volumes.
