#!/usr/bin/env bash
set -euo pipefail
echo "🚀 Building VitalX frontend..."
npm --prefix apps/web ci
npm --prefix apps/web run build
echo "✅ Frontend build completed"
