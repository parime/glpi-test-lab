#!/usr/bin/env bash
# Récupère les rapports Nessus et Qualys de ce dossier dans les tests unitaires de DefectDojo
# (licence BSD-3-Clause, commit épinglé), puis remplace les adresses et les noms d'hôtes réels par
# des valeurs de documentation (RFC 5737, domaines .example). Rien d'autre n'est modifié.
# Usage : samples/scanners/recuperer.sh   (curl et sed GNU requis, accès Internet)
set -euo pipefail

DEFECTDOJO_COMMIT=279118d3e4b5eb865a790cc7790690c22762c3f4
base="https://raw.githubusercontent.com/DefectDojo/django-DefectDojo/$DEFECTDOJO_COMMIT/unittests/scans"
here=$(cd "$(dirname "$0")" && pwd)

# Nessus (.nessus v2) : analyse du site de démonstration public d'un éditeur.
curl --proto '=https' --tlsv1.2 -fsSL "$base/tenable/nessus/nessus_with_cvssv3.nessus" |
  sed -E \
    -e 's/testphp\.vulnweb\.com/testphp.boutique.example/g' \
    -e 's/ec2-44-228-249-3\.us-west-2\.compute\.amazonaws\.com/ec2-192-0-2-10.compute.example/g' \
    -e 's/\b44\.228\.249\.3\b/192.0.2.10/g' \
    -e 's/\b10\.20\.0\.(0|254)\b/198.51.100.\1/g' \
    -e 's/acunetix\.com/editeur.example/g' \
    -e 's/Acunetix/Editeur/g' \
    > "$here/nessus-boutique.nessus"

# Routeurs des traceroutes du rapport Qualys : chacun reçoit une adresse de 203.0.113.0/24.
routeurs=()
n=1
for ip in 64.39.99.3 \
  64.39.99.70 \
  63.235.42.5 \
  63.235.42.158 \
  129.250.200.137 \
  129.250.5.190 \
  129.250.5.192 \
  129.250.5.195 \
  129.250.5.215 \
  204.70.192.90 \
  204.70.197.26 \
  204.70.207.29 \
  204.70.207.38 \
  206.28.100.137 \
  206.28.101.22 \
  206.28.101.38 \
  216.35.14.46 \
  216.52.125.61 \
  216.52.127.7 \
  216.52.127.71 \
  4.68.71.237; do
  routeurs+=(-e "s/\\b${ip//./\\.}\\b/203.0.113.$n/g")
  n=$((n + 1))
done

# Qualys VM (XML ASSET_DATA_REPORT) : rapport d'exemple sur le laboratoire de démonstration de l'éditeur.
curl --proto '=https' --tlsv1.2 -fsSL "$base/qualys/Qualys_Sample_Report.xml" |
  sed -E \
    -e 's/\.s02\.sjc01\.qualys\.com/.demo.example/g' \
    -e 's/\.trn\.qualys\.com/.formation.example/gI' \
    -e 's/\bTRN\.QUALYS\.COM\b/FORMATION.EXAMPLE/g' \
    -e 's/\btrn\.qualys\.com\b/formation.example/g' \
    -e 's/\b64\.41\.200\.2([0-9]{2})\b/192.0.2.\1/g' \
    -e 's/NET-64-41-200-0-1/NET-192-0-2-0-1/g' \
    -e 's/Qualys SAVV-S233755-0/Laboratoire de demonstration/g' \
    -e 's/CENTURYLINK-LEGACY-SAVVIS-BLK30/FAI-EXEMPLE-BLK30/g' \
    -e 's/CenturyLink Communications, LLC/Fournisseur d acces fictif/g' \
    "${routeurs[@]}" \
    > "$here/qualys-demo.xml"

ls -l "$here/nessus-boutique.nessus" "$here/qualys-demo.xml"
