#!/usr/bin/env bash
# Crochet de la brique asterisk-ami (voir lib/brique.sh) : vérifie que le faux serveur AMI accepte
# le compte glpi-lecture et liste ses contacts. Aucune donnée à créer (postes dans data.json).
# shellcheck disable=SC1091
. "$LAB_ROOT/lib/brique.sh"

# Login, PJSIPShowContacts, Logoff ; affiche le nombre de contacts (vide si refus).
contacts() {
  "$PY" - "$LAB_ASTERISK_AMI_SECRET" <<'PYEOF'
import socket, sys
s = socket.create_connection(("localhost", 8171), timeout=10)
f = s.makefile("rb")
f.readline()
s.sendall(("Action: Login\r\nUsername: glpi-lecture\r\nSecret: %s\r\nEvents: off\r\n\r\n"
           "Action: PJSIPShowContacts\r\n\r\nAction: Logoff\r\n\r\n" % sys.argv[1]).encode())
data = b""
while True:
    chunk = s.recv(65536)
    if not chunk:
        break
    data += chunk
for line in data.decode().split("\r\n"):
    if line.startswith("ListItems: "):
        print(line.split(": ", 1)[1])
PYEOF
}

contacts_ok() { [ -n "$(contacts 2>/dev/null)" ]; }

seed() {
  wait_for "faux AMI joignable (localhost:8171)" 600 contacts_ok
  info "prêt : $(contacts) contacts ; dans GLPI, hôte asterisk-ami, port 5038, utilisateur glpi-lecture,"
  info "secret LAB_ASTERISK_AMI_SECRET de .env"
}

prepare() { :; }
reset() { :; }
# Réglages du plugin Inventaire téléphonie, pas une connexion de l'Inventaire Docker : rien ici.
connect() { :; }

"${1:?action attendue : prepare, seed, reset, connect ou contacts}"
