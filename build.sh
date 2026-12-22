#!/usr/bin/env bash
set -euo pipefail
npm --prefix apps/web ci
npm --prefix apps/web run build
echo "✅ Frontend build completed"
