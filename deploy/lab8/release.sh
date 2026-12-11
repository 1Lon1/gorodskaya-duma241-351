#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "$0")"
runtime=${LAB8_RUNTIME:-$HOME/duma-lab8/runtime}
candidate=$1
if [[ ! "$candidate" =~ ^lab5-api:([0-9a-f]{40})$ ]]; then
  echo 'Expected a CI image tagged with a full commit SHA' >&2
  exit 2
fi
revision=${BASH_REMATCH[1]}
actual=$(docker image inspect -f '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$candidate")
if [[ "$actual" != "$revision" ]]; then
  echo 'Image revision does not match the tag' >&2
  exit 2
fi

umask 077
exec 9>"$runtime/release.lock"
flock -n 9
previous=''
if [[ -f "$runtime/image" ]]; then
  previous=$(<"$runtime/image")
fi
compose=(docker compose --env-file "$runtime/lab8.env" -f compose.yaml)
export DUMA_IMAGE="$candidate"
"${compose[@]}" config --quiet

if ! "${compose[@]}" run --rm --no-deps -T app python -c '
from database import engine
try:
    with engine.connect() as conn:
        conn.exec_driver_sql("SELECT 1").scalar_one()
except Exception:
    raise SystemExit("Database preflight failed. Check host, port and access.")
'; then
  echo 'Release rejected before replacing the running application' >&2
  exit 1
fi
echo 'Database preflight passed'

if [[ -z "$previous" ]]; then
  "${compose[@]}" run --rm --no-deps -T app python -c \
    'from database import Base, engine; import models; Base.metadata.create_all(bind=engine)'
fi

if "${compose[@]}" up -d --wait --wait-timeout 240 && \
    python3 smoke.py http://192.168.56.10:18088; then
  printf '%s\n' "$candidate" > "$runtime/image.new"
  mv -f -- "$runtime/image.new" "$runtime/image"
  echo "Release accepted: $candidate"
else
  if [[ -n "$previous" ]]; then
    export DUMA_IMAGE="$previous"
    "${compose[@]}" up -d --no-deps --wait --wait-timeout 240 app
    python3 smoke.py http://192.168.56.10:18088
    echo "Restored: $previous" >&2
  else
    "${compose[@]}" stop app
  fi
  exit 1
fi
