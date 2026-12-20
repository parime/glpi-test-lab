# Déclarations VEX : OpenVEX et CycloneDX VEX

## OpenVEX produit par vexctl

Document **réel**, produit par `vexctl` v0.3.0, l'outil officiel du projet OpenVEX
(https://github.com/openvex/vexctl, licence Apache-2.0), compilé dans l'image officielle
`golang:1.25-alpine`. Les déclarations portent sur la vitrine **fictive** `boutique-web` et sur des
vulnérabilités que Trivy trouve vraiment dans ses dépendances (voir
[../sbom/boutique-web.cdx.json](../sbom/)).

| Fichier | Format | Déclarations |
|---|---|---|
| `boutique-web.openvex.json` | OpenVEX 0.2.0 | CVE-2021-23337 non affecté (code vulnérable jamais exécuté), CVE-2020-8203 affecté (action : mise à jour), CVE-2021-44906 en cours d'analyse, CVE-2021-3749 corrigé |

Documentation du format : https://github.com/openvex/spec/blob/main/OPENVEX-SPEC.md .
L'identifiant `@id` en `https://openvex.dev/docs/public/...` est celui que `vexctl` génère par
défaut, pas un document publié.

## CycloneDX VEX de source libre

`example-app.cdx-vex.json` : exemple officiel du projet CycloneDX, repris sans modification de
https://github.com/CycloneDX/bom-examples (licence CC0-1.0, commit
`7d9172d00c88c05a8f1ccb90589d111870fc9d86`, fichier `VEX/vex.json`), par
[../sbom/recuperer.sh](../sbom/recuperer.sh). Il va avec le SBOM `../sbom/example-app.cdx.json`
(`VEX/bom.json`) : CVE-2020-25649 de jackson-databind déclarée **non affectée** (code vulnérable
jamais exécuté), avec un score CVSS. Format : CycloneDX 1.4, https://cyclonedx.org/capabilities/vex/ .

## Pour quel import

Plugin **GRC** (glpi-iso27001-management), onglet **SBOM et VEX** d'une application, cadre
**Importer un document VEX** (lecteur `src/Services/Sbom/SbomParser.php`, `parseVex`). Vérifié avec
ce lecteur : 4 déclarations lues, statuts et justification reconnus, aucune erreur. Import réel vérifié le 20/12/2026 sur une instance GLPI 12 de test
avec GRC 2.114.0 (`ProductSbom::importVex`) : 4 déclarations enregistrées, puis purgées.
Le CycloneDX VEX est lu de même (1 déclaration, statut, justification et score reconnus) et
`ProductSbom::importVex` l'enregistre (1 déclaration), puis purgée.

## Importer pas à pas

1. Importez d'abord le SBOM `../sbom/boutique-web.cdx.json` dans une application de test, version
   `1.0.0` (voir [../sbom/README.md](../sbom/README.md)).
2. Même application, onglet **SBOM et VEX**, cadre **Importer un document VEX** : choisissez
   `boutique-web.openvex.json`, cliquez sur **Importer**.
3. Sur la carte de la version, les quatre vulnérabilités citées prennent leur statut VEX (Non
   affecté, Affecté, En cours d'analyse, Corrigé).
4. Pour le CycloneDX VEX : importez `../sbom/example-app.cdx.json` (version `1.0.0`) dans une
   autre application de test, puis `example-app.cdx-vex.json` dans **Importer un document VEX** ;
   CVE-2020-25649 passe « Non affecté ».
5. Pour nettoyer : supprimez les applications de test.

## Régénérer

```bash
samples/vex/produire.sh
```

Docker et accès Internet requis (compilation de vexctl, cache Go dans le volume Docker
`lab-samples-go-cache`). Les dates et l'identifiant du document changent à chaque exécution.
Le CycloneDX VEX se récupère avec `samples/sbom/recuperer.sh` (curl requis).
