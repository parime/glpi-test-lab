# Analyses d'infrastructure as code : Checkov, KICS, Trivy

Rapports **réels**, produits par les outils eux-mêmes (images Docker officielles, versions
épinglées) contre une cible volontairement mal configurée et **fictive** : [cible/](cible/)
(Terraform AWS jamais déployé, manifeste Kubernetes, Dockerfile ; noms en `.example`).

| Fichier | Outil, version | Format | Documentation du format |
|---|---|---|---|
| `checkov.sarif` | Checkov 3.4.15 (`bridgecrew/checkov:3.4.15`, licence Apache-2.0) | SARIF 2.1.0 | https://www.checkov.io/8.Outputs/SARIF.html |
| `kics.json` | KICS v2.2.3 (`checkmarx/kics:v2.2.3`, licence Apache-2.0) | JSON de KICS | https://docs.kics.io/latest/results/ |
| `kics.sarif` | KICS v2.2.3 | SARIF 2.1.0 | https://docs.kics.io/latest/results/ |
| `trivy-config.json` | Trivy 0.76.1 (`aquasec/trivy:0.76.1`, licence Apache-2.0) | JSON de `trivy config` | https://trivy.dev/latest/docs/configuration/reporting/ |

Particularités des vrais outils, gardées telles quelles : les SARIF de Checkov et de KICS ne
donnent pas de date d'analyse (pas de `invocations`), et Checkov écrit le chemin du manifeste
Kubernetes en `cible/cible/deploiement.yaml`.

## Pour quel import

Plugin **GRC** (glpi-iso27001-management), import des analyses d'infrastructure as code
(issue parime/glpi-iso27001-management#1447, lecteur `src/Services/CodeSecurity/IacScanParser.php`).
Vérifié avec ce lecteur : 45 constats Checkov, 48 constats KICS (JSON), 40 constats KICS (SARIF),
37 constats Trivy, aucune erreur. L'import dans GLPI sera vérifié une fois cet import publié
(PR parime/glpi-iso27001-management#1670 en cours).

## Importer pas à pas

1. Dans GLPI, créez (ou choisissez) une application de test, par exemple « Portail démo »
   (Parc > Applications).
2. Ouvrez Sécurité technique > **Sécurité du code**, cadre **Analyses d'infrastructure as code**.
3. Choisissez l'application, le fichier (`checkov.sarif`, `kics.json`, `kics.sarif` ou
   `trivy-config.json`), puis cliquez sur **Importer le rapport**.
4. Les constats apparaissent dans les **alertes ouvertes** avec le badge **Infrastructure as code**.
   Importer deux fois le même fichier est refusé (comportement attendu).
5. Pour nettoyer : bouton corbeille de l'historique (efface les résultats d'un outil pour
   l'application), puis supprimez l'application de test.

## Régénérer

```bash
samples/iac/produire.sh
```

Docker requis ; Trivy télécharge ses règles au premier lancement. Les dates et identifiants
changent à chaque exécution, les constats restent les mêmes tant que les versions ne bougent pas.
