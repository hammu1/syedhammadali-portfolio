#!/usr/bin/env bash
# Deploy the portfolio to Netlify via the REST API.
#
# Why the API and not netlify-cli: npm on this machine fails with
# SELF_SIGNED_CERT_IN_CHAIN (a TLS-intercepting proxy), so the CLI can't be
# installed. curl works fine, so we talk to the API directly.
#
# Usage:
#   1. Create a token: https://app.netlify.com/user/applications#personal-access-tokens
#   2. Run:  NETLIFY_TOKEN=xxxxx ./deploy.sh
#
# Your token is never written to disk or echoed.

set -euo pipefail

ZIP="$(cd "$(dirname "$0")" && pwd)/portfolio-deploy.zip"
API="https://api.netlify.com/api/v1"

if [ -z "${NETLIFY_TOKEN:-}" ]; then
  echo "ERROR: set NETLIFY_TOKEN first." >&2
  echo "  Create one at https://app.netlify.com/user/applications#personal-access-tokens" >&2
  echo "  Then run:  NETLIFY_TOKEN=xxxxx ./deploy.sh" >&2
  exit 1
fi

if [ ! -f "$ZIP" ]; then
  echo "ERROR: $ZIP not found. Rebuild it with:" >&2
  echo "  cd dist && python3 -c \"import zipfile;z=zipfile.ZipFile('../portfolio-deploy.zip','w',zipfile.ZIP_DEFLATED);[z.write(f) for f in ['index.html','netlify.toml','robots.txt','sitemap.xml']];z.close()\"" >&2
  exit 1
fi

AUTH="Authorization: Bearer $NETLIFY_TOKEN"

echo "Looking up your Netlify sites..."
SITE_ID=$(curl -sf -H "$AUTH" "$API/sites?per_page=100" | python3 -c "
import json,sys
sites = json.load(sys.stdin)
for s in sites:
    if 'syedhammadali' in (s.get('name') or '') or 'syedhammadali' in (s.get('url') or ''):
        print(s['site_id']); break
else:
    sys.stderr.write('Sites found on this account:\n')
    for s in sites:
        sys.stderr.write('  - %s  (%s)\n' % (s.get('name'), s.get('url')))
    sys.exit(1)
")

if [ -z "$SITE_ID" ]; then
  echo "ERROR: could not find a site matching 'syedhammadali'." >&2
  echo "Pass the site ID explicitly:  SITE_ID=<id> NETLIFY_TOKEN=xxx ./deploy.sh" >&2
  exit 1
fi

echo "Site ID: $SITE_ID"
echo "Deploying $ZIP to production..."

RESP=$(curl -sf -X POST \
  -H "$AUTH" \
  -H "Content-Type: application/zip" \
  --data-binary "@$ZIP" \
  "$API/sites/$SITE_ID/deploys")

echo "$RESP" | python3 -c "
import json,sys
d = json.load(sys.stdin)
print('Deploy ID :', d.get('id'))
print('State     :', d.get('state'))
print('Live URL  :', d.get('ssl_url') or d.get('url'))
print('Log       :', d.get('admin_url','') + '/deploys/' + str(d.get('id','')))
"

echo
echo "Done. Netlify takes ~10-30s to finish processing."
echo "Then hard-refresh the site (Ctrl+Shift+R) to bypass your browser cache."
echo
echo "NEXT: enable form notifications so submissions reach your inbox:"
echo "  Netlify dashboard -> Forms -> contact -> Settings -> Form notifications"
