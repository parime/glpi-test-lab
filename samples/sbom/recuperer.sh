#!/usr/bin/env bash
# Récupère les SBOM de sources libres de ce dossier et le VEX CycloneDX de samples/vex, sans aucune
# modification, à des commits épinglés :
# - CycloneDX/bom-examples (CC0-1.0) : SBOM de Laravel 7.12.0 avec licences, couple SBOM et VEX
#   d'exemple ;
# - spdx/spdx-examples (GPL-3.0, comme ce dépôt) : SBOM SPDX 2.3 avec licences.
# Usage : samples/sbom/recuperer.sh   (curl requis, accès Internet)
set -euo pipefail

CYCLONEDX_COMMIT=7d9172d00c88c05a8f1ccb90589d111870fc9d86
SPDX_COMMIT=08a3552c7a5348f79ae996196a5c4f99e068607e
cdx="https://raw.githubusercontent.com/CycloneDX/bom-examples/$CYCLONEDX_COMMIT"
spdx="https://raw.githubusercontent.com/spdx/spdx-examples/$SPDX_COMMIT"
here=$(cd "$(dirname "$0")" && pwd)

curl --proto '=https' --tlsv1.2 -fsSL -o "$here/laravel-7.12.0.cdx.json" "$cdx/SBOM/laravel-7.12.0/bom.1.4.json"
curl --proto '=https' --tlsv1.2 -fsSL -o "$here/example-app.cdx.json" "$cdx/VEX/bom.json"
curl --proto '=https' --tlsv1.2 -fsSL -o "$here/../vex/example-app.cdx-vex.json" "$cdx/VEX/vex.json"
curl --proto '=https' --tlsv1.2 -fsSL -o "$here/acme-application.spdx.json" "$spdx/presentations/SBOMS-SPDX-Now-and-Future/ACME-v2.3.spdx.json"
curl --proto '=https' --tlsv1.2 -fsSL -o "$here/hello-server.spdx.json" "$spdx/software/example11/spdx2.3/sbom.spdx.json"

ls -l "$here"/laravel-7.12.0.cdx.json "$here"/example-app.cdx.json "$here"/acme-application.spdx.json \
  "$here"/hello-server.spdx.json "$here/../vex/example-app.cdx-vex.json"
