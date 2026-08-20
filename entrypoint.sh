#!/bin/bash
set -e

echo "Waiting for PostgreSQL database at ${POSTGRES_HOST}:${POSTGRES_PORT}..."

while ! python -c "
import socket, sys, os
port = int(os.environ.get('POSTGRES_PORT', 5432))
host = os.environ.get('POSTGRES_HOST', 'db')
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.settimeout(2)
try:
    s.connect((host, port))
    s.close()
    sys.exit(0)
except Exception:
    sys.exit(1)
"; do
  sleep 1
done

echo "PostgreSQL is ready!"

# Apply migrations
echo "Applying database migrations..."
python manage.py migrate --noinput

exec "$@"
