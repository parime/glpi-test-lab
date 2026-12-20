# Nomenclatures logicielles (SBOM) : CycloneDX et SPDX

## Produits par Trivy sur les projets de démonstration

SBOM **réels**, produits par Trivy 0.76.1 (`aquasec/trivy:0.76.1`, licence Apache-2.0) à partir
des projets de démonstration **fictifs** du labo ([stack/forgejo/demo](../../stack/forgejo/demo)),
dont les dépendances ont des vulnérabilités connues.

| Fichier | Projet analysé | Format | Contenu |
|---|---|---|---|
| `boutique-web.cdx.json` | `boutique-web` (npm) | CycloneDX 1.7 JSON, `--scanners vuln` | 5 composants, 38 vulnérabilités connues (section `vulnerabilities`) |
| `api-commandes.cdx.json` | `api-commandes` (Python) | CycloneDX 1.7 JSON | 4 composants, sans vulnérabilités |
| `portail-php.spdx.json` | `portail-php` (Composer) | SPDX 2.3 JSON | 3 paquets |

Documentation des formats : CycloneDX https://cyclonedx.org/specification/overview/ ,
SPDX 2.3 https://spdx.github.io/spdx-spec/v2.3/ , sortie de Trivy
https://trivy.dev/latest/docs/supply-chain/sbom/ .

Les fichiers de verrouillage des projets de démonstration ne portent pas de licence : ces SBOM
n'en contiennent donc pas. Les SBOM de sources libres ci-dessous en ont.

## Repris de sources libres (avec licences)

Exemples officiels des projets CycloneDX et SPDX, repris sans modification par
[recuperer.sh](recuperer.sh) (commits épinglés). Ils portent les licences des composants
(identifiants et expressions SPDX), utiles pour le suivi des licences
(parime/glpi-iso27001-management#1665).

| Fichier | Origine, licence | Format | Contenu |
|---|---|---|---|
| `laravel-7.12.0.cdx.json` | https://github.com/CycloneDX/bom-examples `SBOM/laravel-7.12.0/bom.1.4.json`, CC0-1.0 | CycloneDX 1.4 | Laravel 7.12.0 : 62 composants, tous avec licence (MIT, BSD-3-Clause, Apache-2.0) |
| `example-app.cdx.json` | même dépôt, `VEX/bom.json`, CC0-1.0 | CycloneDX 1.3 | 3 composants Java avec licence Apache-2.0 ; va avec `../vex/example-app.cdx-vex.json` |
| `acme-application.spdx.json` | https://github.com/spdx/spdx-examples `presentations/SBOMS-SPDX-Now-and-Future/ACME-v2.3.spdx.json`, GPL-3.0 | SPDX 2.3 | application fictive « Acme » : 3 paquets, 2 avec licence (MIT, Apache-2.0) |
| `hello-server.spdx.json` | même dépôt, `software/example11/spdx2.3/sbom.spdx.json`, GPL-3.0 | SPDX 2.3 | 3 paquets avec licence, dont une expression `MIT OR Apache-2.0` |

Les composants cités sont des logiciels libres publics ; les auteurs des documents sont fictifs
(« Jane Doe », « ExampleCodeInspect ») ou des outils.

## Pour quel import

Plugin **GRC** (glpi-iso27001-management), onglet **SBOM et VEX** d'une application (lecteur
`src/Services/Sbom/SbomParser.php`). Vérifié avec ce lecteur : aucune erreur, nombres de
composants et de vulnérabilités ci-dessus. Import réel vérifié le 20/12/2026 sur une instance
GLPI 12 de test avec GRC 2.114.0 (`ProductSbom::importSbom`) : les trois fichiers sont acceptés,
composants et vulnérabilités enregistrés, puis purgés. Les quatre SBOM de sources libres sont
lus et importés de même (62, 3, 3 et 3 composants, licences lues), puis purgés.

## Importer pas à pas

1. Dans GLPI, créez une application de test, par exemple « Boutique web démo »
   (Parc > Applications).
2. Ouvrez-la, onglet **SBOM et VEX**, cadre **Importer un SBOM**.
3. Saisissez la version (par exemple `1.0.0`), choisissez `boutique-web.cdx.json`, cliquez sur
   **Importer**.
4. La carte de la version liste les vulnérabilités connues ; dépliez **Composants** pour le
   détail (nom, version, purl).
5. Pour tester le VEX, importez ensuite [../vex/boutique-web.openvex.json](../vex/) dans
   **Importer un document VEX** de la même application.
6. Pour nettoyer : supprimez l'application de test (et ses SBOM).

## Régénérer

```bash
samples/sbom/produire.sh     # SBOM produits par Trivy
samples/sbom/recuperer.sh    # SBOM et VEX de sources libres (curl, accès Internet)
```

Docker et accès Internet requis (base de vulnérabilités de Trivy, gardée dans le volume Docker
`lab-samples-trivy-cache`). Le nombre de vulnérabilités grandit avec la base.
