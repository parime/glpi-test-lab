#!/usr/bin/env bash
# Crochet de la brique wazo-api (voir lib/brique.sh) : vérifie que le faux Wazo délivre un jeton
# wazo-auth et liste les appareils de wazo-confd. Aucune donnée à créer (postes dans data.json).
# shellcheck disable=SC1091
. "$LAB_ROOT/lib/brique.sh"

BASE=http://localhost:8172/api

token() {
  curl -fsS -m 10 -u "glpi-lecture:$LAB_WAZO_API_PASSWORD" -H 'Content-Type: application/json' \
    -d '{"expiration": 300}' "$BASE/auth/0.1/token" | json_get data.token
}

token_ok() { token | grep -q .; }

seed() {
  wait_for "faux Wazo joignable (http://localhost:8172)" 600 token_ok
  local count
  count=$(curl -fsS -m 10 -H "X-Auth-Token: $(token)" "$BASE/confd/1.1/devices" | json_get total)
  info "prêt : $count appareils ; dans GLPI, adresse http://wazo-api:8080, utilisateur glpi-lecture,"
  info "mot de passe LAB_WAZO_API_PASSWORD de .env"
}

prepare() { :; }
reset() { :; }
# Réglages du plugin Inventaire téléphonie, pas une connexion de l'Inventaire Docker : rien ici.
connect() { :; }

"${1:?action attendue : prepare, seed, reset ou connect}"
