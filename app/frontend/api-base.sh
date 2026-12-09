#!/bin/sh
# Runs when the web container starts (nginx's /docker-entrypoint.d): writes config.js with
# the API's address from the API_BASE environment variable, so the same image works on a
# laptop and in the cloud. Empty API_BASE: the pages call the API on their own address.
set -eu
value=$(printf '%s' "${API_BASE:-}" | sed 's/\\/\\\\/g; s/"/\\"/g')
printf '// Written at container start from API_BASE.\nwindow.API_BASE = "%s";\n' "$value" \
  > /usr/share/nginx/html/static/js/config.js
echo "api-base.sh: API_BASE=${API_BASE:-<same address>}"
