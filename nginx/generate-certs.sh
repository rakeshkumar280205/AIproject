#!/usr/bin/env sh
# ─────────────────────────────────────────────────────────────────────────────
# generate-certs.sh — Generate self-signed TLS certificates for local HTTPS
#
# Usage:
#   chmod +x nginx/generate-certs.sh
#   ./nginx/generate-certs.sh          # Creates certs/ directory with certs
#
# For production, replace with real certs from Let's Encrypt / your CA.
# ─────────────────────────────────────────────────────────────────────────────
set -e

CERT_DIR="$(dirname "$0")/certs"
mkdir -p "$CERT_DIR"

if [ -f "$CERT_DIR/server.crt" ] && [ -f "$CERT_DIR/server.key" ]; then
  echo "[INFO] Certificates already exist in $CERT_DIR — skipping generation."
  echo "       Delete them and re-run to regenerate."
  exit 0
fi

echo "[INFO] Generating self-signed TLS certificate in $CERT_DIR ..."

openssl req -x509 -nodes -newkey rsa:4096 \
  -keyout "$CERT_DIR/server.key" \
  -out    "$CERT_DIR/server.crt" \
  -days   3650 \
  -subj   "/C=US/ST=Local/L=Local/O=EnterpriseKA/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"

chmod 600 "$CERT_DIR/server.key"
chmod 644 "$CERT_DIR/server.crt"

echo "[OK] Certificates written to:"
echo "     Key:  $CERT_DIR/server.key"
echo "     Cert: $CERT_DIR/server.crt"
echo ""
echo "[TIP] To trust locally on macOS: sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain $CERT_DIR/server.crt"
echo "[TIP] To trust locally on Ubuntu: sudo cp $CERT_DIR/server.crt /usr/local/share/ca-certificates/eka.crt && sudo update-ca-certificates"
echo "[TIP] On Windows: Import $CERT_DIR/server.crt into 'Trusted Root Certification Authorities' in certmgr.msc"
