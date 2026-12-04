#!/usr/bin/env bash
set -o errexit

TARGET_DB_DIR="${DB_DIR:-/data}"
mkdir -p "$TARGET_DB_DIR"

# Sobrescreve os bancos no volume persistente SOMENTE neste deploy inicial
for db_file in jb_tintas.db banco_tintometrico.db banco_rh.db; do
    if [ -f "dados/$db_file" ]; then
        echo "Sobrescrevendo $TARGET_DB_DIR/$db_file com dados/$db_file..."
        cp -f "dados/$db_file" "$TARGET_DB_DIR/$db_file"
    fi
done

python manage.py migrate --noinput
gunicorn jb_sistema.wsgi:application --bind 0.0.0.0:${PORT:-8000}
