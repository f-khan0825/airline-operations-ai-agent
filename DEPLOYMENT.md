# Azure App Service deployment

This guide is for deploying the fictional BaggageOps prototype on a Linux
Azure App Service web app. No Azure resources are created by this repository.

## Provisioning

1. Use a personal Azure subscription and a new resource group (for example,
   `rg-baggageops-dev`). Select Code, Linux, and Python 3.11 if available.
2. Choose the Free (F1) App Service plan if available. Review any costs before
   selecting a paid tier. Enable HTTPS-only.
3. Deploy the GitHub main branch through Deployment Center using GitHub Actions,
   with dependency installation from requirements.txt.
4. In the app's startup command, use `bash scripts/start_azure.sh`.
5. Set `AIRLINE_DB_PATH` to `/home/data/baggageops.sqlite3` for the demo SQLite
   database. Keep a single application instance. SQLite is not intended here
   for distributed production workloads.

## Protect the live agent before enabling it

New Azure deployments deliberately reject live OpenAI calls unless the Azure
environment variable `AIRLINE_ENABLE_LIVE_AI` is explicitly set to `true`.
Do not add an OpenAI key or enable live analysis until the service is protected.

Enable App Service built-in authentication (Microsoft Entra ID) and configure
unauthenticated requests to require sign-in. Restrict permitted users and verify
an anonymous browser cannot access the dashboard or API. For additional safety,
do not use real passenger data; the workflow is synthetic and reviewer names are
demo labels rather than verified identity claims.

Once access is restricted, use an independent project-scoped OpenAI production
credential and set it in the App Service environment variables as
`OPENAI_API_KEY`. Set `AIRLINE_ENABLE_LIVE_AI=true` only after unauthenticated
access is blocked. Do not commit credentials, upload local state, or put the key
in frontend code. Set and monitor a small API spending limit.

## Verification

- Confirm `/health` and the console work with authorized access.
- Confirm anonymous access is rejected.
- Run a fictional case through analysis, approval and simulated execution.
- Confirm audit records remain visible after an application restart.
- Confirm the GitHub CI and Azure deployment workflows succeed.

Microsoft Azure documentation:
- https://learn.microsoft.com/azure/app-service/quickstart-python
- https://learn.microsoft.com/azure/app-service/scenario-secure-app-authentication-app-service

Deployment is not complete until the actual Azure resource and protected
end-to-end workflow have been independently verified.
