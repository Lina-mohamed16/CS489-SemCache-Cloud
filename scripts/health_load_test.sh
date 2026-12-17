#!/usr/bin/env bash
# Reproduce the lightweight scaling test used on 17 December 2026.
# Run only against your own ALB from the allowed IP, after benchmarks finish.
set -eu
URL="${1:?Usage: bash scripts/health_load_test.sh http://YOUR-ALB-DNS}"
for i in $(seq 1 480); do
  curl -s --max-time 5 -o /dev/null -w "Request $i: HTTP %{http_code}\n" "${URL%/}/health" || true
  sleep 1
done
