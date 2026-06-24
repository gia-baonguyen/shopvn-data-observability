#!/bin/bash
# ============================================================
# Tạo nhiều database trong PostgreSQL khi container khởi động
# ============================================================
# Mỗi database phục vụ 1 mục đích:
#   - airflow:    Metadata của Airflow
#   - warehouse:  Data warehouse (chính của project)
#   - marquez:    Metadata của Marquez (lineage)
# ============================================================

set -e
set -u

function create_database() {
    local database=$1
    echo "  → Creating database '$database'"
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" <<-EOSQL
        CREATE DATABASE $database;
        GRANT ALL PRIVILEGES ON DATABASE $database TO $POSTGRES_USER;
EOSQL
}

if [ -n "${POSTGRES_MULTIPLE_DATABASES:-}" ]; then
    echo "Multiple database creation requested: $POSTGRES_MULTIPLE_DATABASES"
    for db in $(echo $POSTGRES_MULTIPLE_DATABASES | tr ',' ' '); do
        create_database $db
    done
fi

# Tạo user 'airflow' (config Airflow dùng user này)
echo "  → Creating user 'airflow'"
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" <<-EOSQL
    CREATE USER airflow WITH PASSWORD 'airflow';
    GRANT ALL PRIVILEGES ON DATABASE airflow TO airflow;
EOSQL

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname airflow <<-EOSQL
    GRANT ALL ON SCHEMA public TO airflow;
    ALTER SCHEMA public OWNER TO airflow;
EOSQL

# Tạo user 'marquez' (Marquez default config dùng user này)
echo "  → Creating user 'marquez'"
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" <<-EOSQL
    CREATE USER marquez WITH PASSWORD 'marquez';
    GRANT ALL PRIVILEGES ON DATABASE marquez TO marquez;
EOSQL

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname marquez <<-EOSQL
    GRANT ALL ON SCHEMA public TO marquez;
    ALTER SCHEMA public OWNER TO marquez;
EOSQL

echo "Done!"
