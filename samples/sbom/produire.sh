#!/usr/bin/env bash
# Régénère les SBOM de ce dossier avec Trivy (image officielle, version épinglée), à partir des
# projets de démonstration fictifs du labo (stack/forgejo/demo).
# Usage : samples/sbom/produire.sh   (depuis n'importe quel dossier ; Docker requis, accès Internet
# pour la base de vulnérabilités de Trivy)
set -euo pipefail

TRIVY_IMAGE=aquasec/trivy:0.76.1

here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../.." && pwd)
# Sous Git Bash (Windows), Docker attend un chemin Windows et aucune conversion automatique.
if command -v cygpath >/dev/null 2>&1; then
  here=$(cygpath -m "$here")
  repo=$(cygpath -m "$repo")
  export MSYS_NO_PATHCONV=1
fi

trivy() {
  docker run --rm -v "$repo:/repo" -w /repo/stack/forgejo/demo \
    -v lab-samples-trivy-cache:/root/.cache/trivy "$TRIVY_IMAGE" "$@"
}

# CycloneDX avec les vulnérabilités connues des dépendances (section « vulnerabilities »).
trivy fs --quiet --format cyclonedx --scanners vuln -o /repo/samples/sbom/boutique-web.cdx.json boutique-web
# CycloneDX sans vulnérabilités (inventaire seul).
trivy fs --quiet --format cyclonedx -o /repo/samples/sbom/api-commandes.cdx.json api-commandes
# SPDX 2.3 en JSON.
trivy fs --quiet --format spdx-json -o /repo/samples/sbom/portail-php.spdx.json portail-php

ls -l "$here"/*.cdx.json "$here"/*.spdx.json
