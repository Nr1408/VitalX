#!/usr/bin/env bash
set -euo pipefail
echo "🚀 Building VitalX frontend..."
npm --prefix web ci
npm --prefix web run build
echo "✅ Frontend build completed"
echo "📦 Copying web files to API directory..."
mkdir -p api/web
cp -r web/dist/* api/web/
echo "✅ Web files copied"
