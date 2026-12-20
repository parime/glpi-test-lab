#!/usr/bin/env bash
# Récupère l'échantillon FOCUS 1.0 de ce dossier dans le dépôt FOCUS-Sample-Data de la FinOps
# Foundation (licence CC BY 4.0, commit épinglé), sans aucune modification.
# Usage : samples/finops/recuperer.sh   (curl requis, accès Internet)
set -euo pipefail

FOCUS_COMMIT=adbdd17a132984d6e8583c149c236d2199c3f5bc
here=$(cd "$(dirname "$0")" && pwd)

curl --proto '=https' --tlsv1.2 -fsSL -o "$here/focus-1.0-sample.csv" \
  "https://raw.githubusercontent.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data/$FOCUS_COMMIT/FOCUS-1.0/focus_sample.csv"

ls -l "$here/focus-1.0-sample.csv"
