#!/usr/bin/env bash
# Régénère les rapports d'analyse d'images de ce dossier avec Trivy et Grype (images Docker
# officielles, versions épinglées), sur deux images publiques et légères, téléchargées depuis
# Docker Hub par les outils eux-mêmes (aucun accès au démon Docker, aucun identifiant).
# Usage : samples/images/produire.sh   (Docker et accès Internet requis)
set -euo pipefail

TRIVY_IMAGE=aquasec/trivy:0.76.1
GRYPE_IMAGE=anchore/grype:v0.124.0
CIBLES=(alpine:3.19.0 nginx:1.25.3-alpine)

here=$(cd "$(dirname "$0")" && pwd)
# Sous Git Bash (Windows), Docker attend un chemin Windows et aucune conversion automatique.
if command -v cygpath >/dev/null 2>&1; then
  here=$(cygpath -m "$here")
  export MSYS_NO_PATHCONV=1
fi

for cible in "${CIBLES[@]}"; do
  nom=${cible//:/-}
  # Trivy : `trivy image -f json`, image lue directement dans le registre.
  docker run --rm -v "$here:/work" -w /work -v lab-samples-trivy-cache:/root/.cache/trivy \
    "$TRIVY_IMAGE" image --quiet --image-src remote --scanners vuln -f json -o "trivy-$nom.json" "$cible"
  # Grype : `grype -o json`, source « registry: » (sans démon Docker).
  docker run --rm -v "$here:/work" -w /work -v lab-samples-grype-cache:/cache -e GRYPE_DB_CACHE_DIR=/cache \
    "$GRYPE_IMAGE" "registry:$cible" -o json --file "grype-$nom.json" -q
done

ls -l "$here"/trivy-*.json "$here"/grype-*.json
