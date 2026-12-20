#!/usr/bin/env bash
# Récupère le profil et le catalogue OSCAL de ce dossier dans usnistgov/oscal-content (NIST,
# domaine public et CC0, commit épinglé), sans aucune modification.
# Usage : samples/oscal/recuperer.sh   (curl requis, accès Internet)
set -euo pipefail

NIST_COMMIT=f0de6d8d8c059d374f15e0ae07508d82e370fc1d
base="https://raw.githubusercontent.com/usnistgov/oscal-content/$NIST_COMMIT/nist.gov/SP800-53/rev5/json"
here=$(cd "$(dirname "$0")" && pwd)

for f in NIST_SP-800-53_rev5_LOW-baseline-resolved-profile_catalog-min.json \
  NIST_SP-800-53_rev5_LOW-baseline_profile.json; do
  curl --proto '=https' --tlsv1.2 -fsSL -o "$here/$f" "$base/$f"
done

ls -l "$here"/NIST_*.json
