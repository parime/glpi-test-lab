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
| [finops/](finops/) | FOCUS 1.0 CSV | FinOps, Gestion > FinOps > Import (pas encore pris en charge, parime/glpi-finops#105) | FinOps Foundation (CC BY 4.0), données anonymisées par l'éditeur |

Chaque fichier a été lu sans erreur par le lecteur correspondant du plugin (nombres de constats,
de composants et de déclarations dans les README).

Lots suivants (issue #11) : Trivy et Grype pour Docker Inventory ; audits AD (PingCastle, Purple
Knight, BloodHound), conformité (OpenSCAP, Lynis), Greenbone, pfSense, Prowler, GoPhish,
journalisation, Jira sur les VM du labo ; script d'import automatique dans une instance de test.
