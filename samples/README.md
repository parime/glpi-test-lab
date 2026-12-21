# Fichiers d'exemple des imports

Pour chaque format importé par un plugin, un **vrai fichier** : produit par le vrai outil (image
Docker officielle, version épinglée, script `produire.sh` à côté pour le régénérer) ou repris
d'une source libre de droits (licence et provenance notées, script `recuperer.sh` qui le télécharge
à un commit épinglé et retire les éventuelles données réelles). Toutes les cibles analysées sont
**fictives** (projets de démonstration du labo, domaines `.example`). Aucune donnée réelle, aucun
secret. Plan d'ensemble : issue #11.

Chaque dossier a son README : d'où vient le format, pour quel import de quel plugin, comment
l'importer pas à pas.

| Dossier | Formats | Plugin, import | Origine |
|---|---|---|---|
| [iac/](iac/) | Checkov SARIF, KICS JSON et SARIF, Trivy config JSON | GRC, Sécurité du code > Analyses d'infrastructure as code | Outils lancés sur une cible fictive |
| [sbom/](sbom/) | CycloneDX 1.3 à 1.7, SPDX 2.3, avec et sans licences | GRC, application > SBOM et VEX > Importer un SBOM | Trivy sur les projets de démonstration ; exemples CycloneDX (CC0) et SPDX (GPL-3.0) |
| [vex/](vex/) | OpenVEX 0.2.0, CycloneDX VEX | GRC, application > SBOM et VEX > Importer un document VEX | vexctl ; exemple CycloneDX (CC0) |
| [scanners/](scanners/) | Nessus `.nessus` v2, Qualys VM XML | GRC, Parc > Sécurité du parc > Rapports des scanners | Tests de DefectDojo (BSD-3-Clause), hôtes remplacés par des adresses de documentation |
| [oscal/](oscal/) | OSCAL 1.2.3 catalogue et profil | GRC, Configuration > Référentiels (catalogue OSCAL, profil OSCAL) | NIST, usnistgov/oscal-content (domaine public, CC0) |
| [images/](images/) | Trivy JSON, Grype JSON (analyses d'images) | Docker Inventory, Parc > Inventaire Docker > Analyses importées | Trivy et Grype sur `alpine:3.19.0` et `nginx:1.25.3-alpine` |
| [finops/](finops/) | FOCUS 1.0 CSV | FinOps, Gestion > FinOps > Import (FOCUS reconnu depuis FinOps 0.9.0, parime/glpi-finops#105) | FinOps Foundation (CC BY 4.0), données anonymisées par l'éditeur |
| [finops/aws-cur/](finops/aws-cur/) | AWS Cost and Usage Report CSV (CUR historique et CUR 2.0) | FinOps, Gestion > FinOps > Import (reconnu depuis FinOps 0.9.0, parime/glpi-finops#3) | Construits d'après la documentation officielle d'AWS, données fictives |
| [finops/azure/](finops/azure/) | Azure Cost Management « Cost and usage details » CSV (coût réel EA, coût amorti MCA) | FinOps, Gestion > FinOps > Import (reconnu depuis FinOps 0.9.0, parime/glpi-finops#4) | Construits d'après la documentation officielle de Microsoft, données fictives |

Chaque fichier a été lu sans erreur par le lecteur correspondant du plugin (nombres de constats,
de composants et de déclarations dans les README).

## Tout importer dans une instance de test

[importer.sh](importer.sh) importe tous ces fichiers dans une instance GLPI **de test**, par le
code d'import des plugins ([importer.php](importer.php), lancé dans le conteneur par la console
PHP, sans aucun SQL écrit à la main), puis affiche un bilan : fichier, import, nombre d'éléments,
état (`OK`, `ÉCHEC`, `IGNORÉ`).

```bash
eval "$(sh ../glpi-test-env/tools/grc-lock.sh take-any)"   # prend une instance libre, pose G12
samples/importer.sh importer          # importe tout dans $G12 et affiche le bilan
samples/importer.sh nettoyer          # supprime tout ce que l'import a créé
sh ../glpi-test-env/tools/grc-lock.sh release                # rend l'instance
```

Le conteneur peut aussi être donné en second argument (`samples/importer.sh importer g12d`).

- **Où** : tout est créé dans une entité dédiée, « Labo : fichiers d'exemple » (sous-entité de la
  racine), avec des noms qui commencent par « Labo samples : » : une application par produit
  (SBOM, VEX) ou par rapport IaC, les imports de scanners et de coûts dans cette entité, le
  référentiel OSCAL « Labo samples : NIST SP 800-53 LOW ».
- **Ce qui est importé** : rapports IaC (si la version de GRC a cet import, sinon `IGNORÉ`),
  SBOM et VEX, rapports Nessus et Qualys, catalogue OSCAL puis son profil, échantillon FOCUS, rapports AWS CUR et exports Azure
  dans FinOps (si le plugin est actif et reconnaît ces formats), analyses d'images Trivy et Grype dans Docker
  Inventory (si le plugin est actif et a l'import des analyses).
- **Relancer** l'import est sans danger : les rapports déjà importés sont reconnus, les lignes de
  coûts connues ne sont pas recréées.
- **Nettoyage** : par les API de GLPI et des plugins (suppression des imports de scanners, des
  résultats IaC, des SBOM et déclarations VEX, des applications, des imports de coûts et des
  ressources FinOps et des analyses d'images Docker Inventory de l'entité, du référentiel OSCAL du labo), puis suppression de l'entité. Le
  journal d'audit de GRC garde la trace des imports et des suppressions.
- Le script ne lit aucun secret : il copie `samples/` dans le conteneur (`/tmp/labo-samples`,
  supprimé à la fin) et ouvre une session GLPI avec le compte `glpi` de l'instance de test.
- Durée : quelques minutes par action sur les instances de glpi-test-env (lecture du catalogue
  OSCAL contrôlé au schéma du NIST, 1 000 lignes de coûts) ; l'avancement s'affiche au fil de l'eau.
- Essai du 21/12/2026 (GLPI 12, GRC 2.114.0, FinOps 0.8.1) : aucun échec ; IaC `IGNORÉ` (import
  pas encore publié, parime/glpi-iso27001-management#1670) ; 7 SBOM, 2 VEX, 2 rapports de scanners,
  catalogue et profil OSCAL (149 mesures), 1 000 lignes FOCUS ; nettoyage complet, entité supprimée.
  Même essai avec Docker Inventory 0.18.0 : quatre rapports Trivy et Grype importés, deux analyses
  gardées (une par image), supprimées au nettoyage.
- Code de sortie : 0 sans échec, 1 si un import a échoué, 2 en cas d'erreur d'usage.

## Formats qui demandent les VM du labo

Audits AD (PingCastle, Purple Knight, BloodHound, partages), OpenSCAP, Lynis, CIS-CAT, Greenbone,
pfSense, Prowler, GoPhish, journalisation et Jira se produisent sur les VM et briques du labo pas
encore montées : suivi dans l'issue #39 (contribution bienvenue).
