# Analyses d'images de conteneurs : Trivy et Grype

Rapports **réels**, produits par les outils eux-mêmes (images Docker officielles, versions
épinglées, licence Apache-2.0) sur deux images **publiques** et légères de Docker Hub, volontairement
anciennes pour avoir des vulnérabilités connues : `alpine:3.19.0` et `nginx:1.25.3-alpine` (celle
de la pile de démonstration du labo). Les outils lisent les images directement dans le registre,
sans démon Docker ni identifiant ; les rapports ne contiennent aucun secret ni chemin de la machine.

| Fichier | Outil, version | Format | Vulnérabilités (lues par le plugin) |
|---|---|---|---|
| `trivy-alpine-3.19.0.json` | Trivy 0.76.1 (`aquasec/trivy:0.76.1`) | `trivy image -f json` | 48 (6 élevées, 23 moyennes, 19 faibles), 48 corrigeables |
| `grype-alpine-3.19.0.json` | Grype 0.124.0 (`anchore/grype:v0.124.0`) | `grype -o json` | 53 (6 critiques, 9 élevées, 32 moyennes, 6 faibles), 48 corrigeables |
| `trivy-nginx-1.25.3-alpine.json` | Trivy 0.76.1 | `trivy image -f json` | 74 (3 critiques, 17 élevées, 29 moyennes, 25 faibles), 74 corrigeables |
| `grype-nginx-1.25.3-alpine.json` | Grype 0.124.0 | `grype -o json` | 212 (26 critiques, 80 élevées, 92 moyennes, 14 faibles), 74 corrigeables |

Documentation des formats : Trivy https://trivy.dev/latest/docs/configuration/reporting/ ,
Grype https://github.com/anchore/grype#output-formats . Les deux outils n'ont pas la même base
ni les mêmes règles de gravité : l'écart des nombres est normal (Grype compte aussi les
vulnérabilités sans correctif).

## Pour quel import

Plugin **Docker Inventory** (glpi-docker-inventory), import des analyses d'images produites hors
du plugin (parime/glpi-docker-inventory#73, lecteur `src/Scan/ScanReportParser.php`,
`ImageScan::import`). Vérifié le 21/12/2026 avec ce lecteur : les quatre fichiers sont reconnus
(outil, image, tag, empreinte, date), nombres ci-dessus. Le plugin garde **une analyse par image,
tag et empreinte** : importer le rapport de Grype après celui de Trivy pour la même image le
remplace (comportement voulu du plugin). Import réel vérifié le 21/12/2026 sur une instance
GLPI 12 de test avec Docker Inventory 0.18.0, par [../importer.sh](../importer.sh) : quatre imports
réussis (deux analyses gardées, une par image), puis supprimées.

## Importer pas à pas

1. Dans GLPI, ouvrez **Parc > Inventaire Docker**, sous-page **Analyses importées**, bloc
   **Importer un rapport**.
2. Dans **Rapport (JSON ou SARIF)**, choisissez un fichier, par exemple
   `trivy-nginx-1.25.3-alpine.json`, laissez **Image analysée** vide et importez : le message donne
   l'image et le nombre de vulnérabilités.
3. L'analyse apparaît avec ses compteurs par gravité ; elle se rattache aux services qui utilisent
   la même image si le parc Docker en contient.
4. Pour nettoyer : supprimez l'analyse dans la liste (bouton corbeille).

Ou tout d'un coup avec [../importer.sh](../importer.sh) (voir [../README.md](../README.md)).

## Régénérer

```bash
samples/images/produire.sh
```

Docker et accès Internet requis (bases de Trivy et de Grype, gardées dans les volumes Docker
`lab-samples-trivy-cache` et `lab-samples-grype-cache`). Les nombres grandissent avec les bases.
