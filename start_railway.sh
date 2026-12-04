#!/usr/bin/env bash
set -o errexit

TARGET_DB_DIR="${DB_DIR:-/data}"
mkdir -p "$TARGET_DB_DIR"

# Blindagem: copia apenas se o arquivo ainda não existir no volume persistente
for db_file in jb_tintas.db banco_tintometrico.db banco_rh.db; do
    if [ -f "dados/$db_file" ] && [ ! -f "$TARGET_DB_DIR/$db_file" ]; then
        echo "Inicializando $TARGET_DB_DIR/$db_file a partir de dados/$db_file..."
        cp "dados/$db_file" "$TARGET_DB_DIR/$db_file"
    fi
done

python manage.py migrate --noinput
gunicorn jb_sistema.wsgi:application --bind 0.0.0.0:${PORT:-8000}
