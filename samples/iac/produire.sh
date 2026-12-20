#!/usr/bin/env bash
# Régénère les rapports d'analyse d'infrastructure as code de ce dossier avec les vrais outils
# (images Docker officielles, versions épinglées), contre la cible fictive du dossier cible/.
# Usage : samples/iac/produire.sh   (depuis n'importe quel dossier ; Docker requis)
set -euo pipefail

CHECKOV_IMAGE=bridgecrew/checkov:3.4.15
KICS_IMAGE=checkmarx/kics:v2.2.3
TRIVY_IMAGE=aquasec/trivy:0.76.1

here=$(cd "$(dirname "$0")" && pwd)
# Sous Git Bash (Windows), Docker attend un chemin Windows et aucune conversion automatique.
if command -v cygpath >/dev/null 2>&1; then
  here=$(cygpath -m "$here")
  export MSYS_NO_PATHCONV=1
fi

# Checkov : sortie SARIF (le JSON natif de Checkov n'est pas documenté, GRC ne le lit pas).
docker run --rm -v "$here:/work" -w /work "$CHECKOV_IMAGE" \
  -d cible --framework terraform kubernetes dockerfile \
  -o sarif --output-file-path checkov-out --soft-fail --quiet >/dev/null
mv "$here/checkov-out/results_sarif.sarif" "$here/checkov.sarif"
rmdir "$here/checkov-out"

# KICS : JSON et SARIF.
docker run --rm -v "$here:/work" -w /work "$KICS_IMAGE" \
  scan -p cible -o . --output-name kics --report-formats json,sarif \
  --no-progress --silent --ignore-on-exit results >/dev/null

# Trivy : analyse de configuration (trivy config), JSON.
docker run --rm -v "$here:/work" -w /work "$TRIVY_IMAGE" \
  config --quiet -f json -o trivy-config.json cible

ls -l "$here"/checkov.sarif "$here"/kics.json "$here"/kics.sarif "$here"/trivy-config.json
