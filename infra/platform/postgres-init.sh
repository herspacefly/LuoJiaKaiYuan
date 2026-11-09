#!/usr/bin/env bash
# Official PostgreSQL entrypoint runs this once, for an empty PGDATA only.
set -Eeuo pipefail
umask 077

for secret_name in gitea_db_password integration_db_password; do
    test -s "/run/secrets/$secret_name" || {
        printf >&2 'Missing nonempty database credential file: %s\n' "$secret_name"
        exit 1
    }
done

# psql reads secret values itself: passwords never enter shell command arguments
# or SQL logs. :'<name>' performs SQL literal escaping.
psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --no-psqlrc --set ON_ERROR_STOP=1 <<'SQL'
\set ECHO none
\set gitea_password `cat /run/secrets/gitea_db_password`
\set integration_password `cat /run/secrets/integration_db_password`
CREATE ROLE gitea LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD :'gitea_password';
CREATE ROLE integration LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD :'integration_password';
CREATE DATABASE gitea OWNER gitea;
CREATE DATABASE integration OWNER integration;
REVOKE ALL ON DATABASE gitea FROM PUBLIC;
REVOKE ALL ON DATABASE integration FROM PUBLIC;
REVOKE ALL ON DATABASE postgres FROM PUBLIC;
\connect gitea
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT ALL ON SCHEMA public TO gitea;
\connect integration
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT ALL ON SCHEMA public TO integration;
SQL
