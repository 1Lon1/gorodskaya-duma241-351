#!/usr/bin/env bash
set -euo pipefail

LAB8_DB_PASSWORD=$(<"$1")
[[ "$LAB8_DB_PASSWORD" =~ ^[0-9a-f]{48}$ ]] || { echo 'Invalid password file' >&2; exit 2; }
export LAB8_DB_PASSWORD

runuser -u postgres --preserve-environment -- psql -X -q -v ON_ERROR_STOP=1 <<'SQL'
\getenv lab8_password LAB8_DB_PASSWORD
SELECT 'CREATE ROLE duma_lab8 LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'duma_lab8') \gexec
ALTER ROLE duma_lab8 PASSWORD :'lab8_password';
SELECT 'CREATE DATABASE duma_lab8 OWNER duma_lab8'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'duma_lab8') \gexec
REVOKE CONNECT ON DATABASE duma_lab8 FROM PUBLIC;
SQL

hba=/etc/postgresql/17/main/pg_hba.conf
rule='host    duma_lab8    duma_lab8    192.168.56.10/32    scram-sha-256'
if ! grep -Fxq "$rule" "$hba"; then
  printf '\n# Duma Lab 8\n%s\n' "$rule" >> "$hba"
  pg_ctlcluster 17 main reload
fi
pg_isready -h 192.168.56.20 -d duma_lab8
