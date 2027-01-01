#!/usr/bin/env bash
# Chay local: bash start.sh
set -e

cd "$(dirname "$0")"

export SHOP_SECRET="${SHOP_SECRET:-$(python3 -c 'import secrets;print(secrets.token_hex(32))')}"
export ADMIN_KEY="${ADMIN_KEY:-admin123}"
export PORT="${PORT:-5000}"

if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi

echo "==> Shop Blox Fruit"
echo "    URL:       http://127.0.0.1:${PORT}"
echo "    Admin key: ${ADMIN_KEY}"
echo "    DB:        ${SHOP_DB:-shop.db}"

exec python3 web.py
