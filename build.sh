#!/usr/bin/env bash
set -euo pipefail
echo "🚀 Building VitalX frontend..."
npm --prefix apps/web ci
npm --prefix apps/web run build
echo "✅ Frontend build completed"
echo "📦 Copying web files to API directory..."
mkdir -p apps/api/web
cp -r apps/web/dist/* apps/api/web/
echo "✅ Web files copied"
