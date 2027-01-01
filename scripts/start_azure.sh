#!/usr/bin/env bash
set -euo pipefail
# Azure App Service Linux expects the Python app to listen on port 8000.
exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
