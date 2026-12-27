#!/usr/bin/env bash
# Crochet de la brique 3cx-api (voir lib/brique.sh) : vérifie que le faux 3CX délivre un jeton
# au client d'API et liste les postes SIP. Aucune donnée à créer (postes dans data.json).
# shellcheck disable=SC1091
. "$LAB_ROOT/lib/brique.sh"

BASE=http://localhost:8173

token() {
  curl -fsS -m 10 -H 'Content-Type: application/x-www-form-urlencoded' \
    --data-urlencode client_id=glpi_inventaire --data-urlencode "client_secret=$LAB_3CX_API_SECRET" \
    --data-urlencode grant_type=client_credentials "$BASE/connect/token" | json_get access_token
}

token_ok() { token | grep -q .; }

seed() {
  wait_for "faux 3CX joignable (http://localhost:8173)" 600 token_ok
  local count
  count=$(curl -fsS -m 10 -H "Authorization: Bearer $(token)" "$BASE/xapi/v1/SipDevices?\$count=true&\$top=1" \
    | "$PY" -c 'import sys, json; print(json.load(sys.stdin).get("@odata.count", ""))')
  info "prêt : $count postes SIP ; dans GLPI, adresse http://3cx-api:8080 (HTTP à autoriser),"
  info "client d'API glpi_inventaire, clé LAB_3CX_API_SECRET de .env"
}

prepare() { :; }
reset() { :; }
# Réglages du plugin Inventaire téléphonie, pas une connexion de l'Inventaire Docker : rien ici.
connect() { :; }

"${1:?action attendue : prepare, seed, reset ou connect}"
