#!/usr/bin/env bash
set -e

mkdir -p /data
mkdir -p /data/media

# Copia cada banco inicial APENAS se ainda não existir no Volume persistente /data
for db in jb_tintas.db banco_tintometrico.db banco_rh.db; do
  if [ ! -f "/data/$db" ] && [ -f "dados/$db" ]; then
    echo "Inicializando $db no volume persistente /data..."
    cp "dados/$db" "/data/$db"
  fi
done

python manage.py migrate --database=default --noinput
python manage.py migrate --database=rh_db --noinput
python manage.py migrate --database=tintometrico_db --noinput
python manage.py collectstatic --noinput

exec gunicorn jb_sistema.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 2 --timeout 120
