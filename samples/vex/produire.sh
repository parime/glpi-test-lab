#!/usr/bin/env bash
# Régénère le document OpenVEX de ce dossier avec vexctl (outil officiel du projet OpenVEX,
# https://github.com/openvex/vexctl, version épinglée), compilé dans l'image officielle de Go.
# Les déclarations portent sur la vitrine fictive boutique-web (voir samples/sbom/boutique-web.cdx.json).
# Usage : samples/vex/produire.sh   (depuis n'importe quel dossier ; Docker et accès Internet requis)
set -euo pipefail

GO_IMAGE=golang:1.25-alpine
VEXCTL_VERSION=v0.3.0

here=$(cd "$(dirname "$0")" && pwd)
# Sous Git Bash (Windows), Docker attend un chemin Windows et aucune conversion automatique.
if command -v cygpath >/dev/null 2>&1; then
  here=$(cygpath -m "$here")
  export MSYS_NO_PATHCONV=1
fi

docker run --rm -v "$here:/work" -w /work -v lab-samples-go-cache:/go "$GO_IMAGE" sh -euc '
  go install "github.com/openvex/vexctl@$0" 2>/dev/null
  produit=pkg:npm/boutique-web@1.0.0
  rm -f boutique-web.openvex.json
  /go/bin/vexctl create --file boutique-web.openvex.json \
    --author "Equipe securite de la boutique fictive" --author-role "Editeur du logiciel" \
    --product "$produit" --subcomponents pkg:npm/lodash@4.17.15 \
    --vuln CVE-2021-23337 --status not_affected \
    --justification vulnerable_code_not_in_execute_path \
    --impact-statement "La fonction template de lodash n est jamais appelee par la vitrine."
  /go/bin/vexctl add --in-place boutique-web.openvex.json \
    --product "$produit" --subcomponents pkg:npm/lodash@4.17.15 \
    --vuln CVE-2020-8203 --status affected \
    --action-statement "Mettre lodash a jour en 4.17.21 ou plus recent."
  /go/bin/vexctl add --in-place boutique-web.openvex.json \
    --product "$produit" --subcomponents pkg:npm/minimist@1.2.0 \
    --vuln CVE-2021-44906 --status under_investigation \
    --status-note "Analyse en cours par l equipe de developpement."
  /go/bin/vexctl add --in-place boutique-web.openvex.json \
    --product "$produit" --subcomponents pkg:npm/axios@0.21.0 \
    --vuln CVE-2021-3749 --status fixed \
    --status-note "Corrige dans la version 1.0.1 de la vitrine (axios 0.21.2)."
' "$VEXCTL_VERSION"

ls -l "$here/boutique-web.openvex.json"
