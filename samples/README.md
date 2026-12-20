# Fichiers d'exemple des imports

Pour chaque format importé par un plugin, un **vrai fichier** : produit par le vrai outil (image
Docker officielle, version épinglée, script `produire.sh` à côté pour le régénérer) ou repris
d'une source libre de droits (licence et provenance notées). Toutes les cibles analysées sont
**fictives** (projets de démonstration du labo, domaines `.example`). Aucune donnée réelle, aucun
secret. Plan d'ensemble : issue #11.

Chaque dossier a son README : d'où vient le format, pour quel import de quel plugin, comment
l'importer pas à pas.

| Dossier | Formats | Plugin, import | Origine |
|---|---|---|---|
| [iac/](iac/) | Checkov SARIF, KICS JSON et SARIF, Trivy config JSON | GRC, Sécurité du code > Analyses d'infrastructure as code | Outils lancés sur une cible fictive |
| [sbom/](sbom/) | CycloneDX 1.7, SPDX 2.3 | GRC, application > SBOM et VEX > Importer un SBOM | Trivy sur les projets de démonstration |
| [vex/](vex/) | OpenVEX 0.2.0 | GRC, application > SBOM et VEX > Importer un document VEX | vexctl |

Chaque fichier a été lu sans erreur par le lecteur correspondant du plugin (nombres de constats,
de composants et de déclarations dans les README).

Lots suivants (issue #11) : audits AD (PingCastle, Purple Knight, BloodHound), conformité
(OpenSCAP, Lynis), Greenbone, pfSense, Trivy et Grype pour Docker Inventory, Prowler, GoPhish,
journalisation, Jira, fixtures DefectDojo (Nessus, Qualys, Nexpose), OSCAL, FOCUS, script
d'import automatique dans une instance de test.
