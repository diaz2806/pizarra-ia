#!/bin/sh
# Rol de solo lectura sobre Gold para el servidor MCP (mínimo privilegio).
set -e
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d pizarra <<SQL
CREATE ROLE pizarra_lector LOGIN PASSWORD '${LECTOR_PASSWORD}';
GRANT CONNECT ON DATABASE pizarra TO pizarra_lector;
GRANT USAGE ON SCHEMA gold TO pizarra_lector;
ALTER DEFAULT PRIVILEGES FOR ROLE "$POSTGRES_USER" IN SCHEMA gold
  GRANT SELECT ON TABLES TO pizarra_lector;
SQL
