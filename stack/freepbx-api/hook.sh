#!/usr/bin/env bash
# Crochet de la brique freepbx-api (voir lib/brique.sh) : vérifie que le faux serveur délivre un
# jeton OAuth2 et répond à fetchAllExtensions. Aucune donnée à créer (postes dans data.json).
# shellcheck disable=SC1091
. "$LAB_ROOT/lib/brique.sh"

BASE=http://localhost:8170/admin/api/api

token_ok() {
  curl -fsS -m 10 -u "glpi-lecture:$LAB_FREEPBX_API_CLIENT_SECRET" \
    -d 'grant_type=client_credentials&scope=gql:core' "$BASE/token" | json_get access_token | grep -q .
}

seed() {
  wait_for "faux FreePBX joignable (http://localhost:8170)" 600 token_ok
  local token count
  token=$(curl -fsS -m 10 -u "glpi-lecture:$LAB_FREEPBX_API_CLIENT_SECRET" \
    -d 'grant_type=client_credentials&scope=gql:core' "$BASE/token" | json_get access_token)
  count=$(curl -fsS -m 10 -H "Authorization: Bearer $token" -H 'Content-Type: application/json' \
    -d '{"query":"{ fetchAllExtensions { totalCount } }"}' "$BASE/gql" | json_get data.fetchAllExtensions.totalCount)
  info "prêt : $count postes ; dans GLPI, adresse http://freepbx-api:8080, client glpi-lecture,"
  info "secret LAB_FREEPBX_API_CLIENT_SECRET de .env"
}

prepare() { :; }
reset() { :; }
# Réglages du plugin Inventaire téléphonie, pas une connexion de l'Inventaire Docker : rien ici.
connect() { :; }

"${1:?action attendue : prepare, seed, reset ou connect}"
