#!/bin/bash
set -e

echo "Installing pgvector extension..."
apt-get update -qq
apt-get install -y -qq postgresql-17-pgvector > /dev/null 2>&1

echo "Creating pgvector extension..."
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    CREATE EXTENSION IF NOT EXISTS vector;
EOSQL

echo "pgvector extension installed successfully"

exec docker-entrypoint.sh "$@"
