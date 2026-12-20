# Rapports de scanners de vulnérabilités : Nessus et Qualys

Nessus et Qualys sont des produits **payants** : ils ne sont pas montés dans le labo (Nessus
Essentials ne permet plus d'exporter). Les fichiers viennent donc d'une **source libre** : les
tests unitaires de DefectDojo (https://github.com/DefectDojo/django-DefectDojo, licence
BSD-3-Clause, commit `279118d3e4b5eb865a790cc7790690c22762c3f4`, dossier `unittests/scans/`). Ce
sont de vrais rapports produits par ces outils.

| Fichier | Fichier d'origine | Format | Documentation officielle du format |
|---|---|---|---|
| `nessus-boutique.nessus` | `tenable/nessus/nessus_with_cvssv3.nessus` | Nessus v2 (XML) | https://static.tenable.com/documentation/nessus_v2_file_format.pdf |
| `qualys-demo.xml` | `qualys/Qualys_Sample_Report.xml` | Qualys VM, rapport par hôte (`ASSET_DATA_REPORT`) | https://cdn2.qualys.com/docs/qualys-api-vmpc-dtd-reference.pdf |

## Modifications apportées (données réelles retirées)

Les rapports d'origine visent des machines réelles (le site de démonstration public d'un éditeur
pour Nessus, le laboratoire de démonstration de Qualys pour Qualys). [recuperer.sh](recuperer.sh)
remplace, et c'est tout :

- adresses des hôtes analysés par des adresses de documentation `192.0.2.0/24` (RFC 5737) ;
- routeurs des traceroutes par `198.51.100.0/24` et `203.0.113.0/24` (RFC 5737) ;
- noms d'hôtes par des noms en `.example` (`testphp.boutique.example`, `demo20.demo.example`,
  `trn-win7.formation.example`...), nom du site visé par « Editeur », informations WHOIS (réseau,
  fournisseur d'accès) par des valeurs fictives.

Les liens de référence (NVD, exploit-db, sites des éditeurs) et le reste du contenu sont intacts.

## Pour quel import

Plugin **GRC** (glpi-iso27001-management), import des rapports de scanners (issue
parime/glpi-iso27001-management#841, lecteurs `src/Services/Scanner/NessusReport.php` et
`QualysReport.php`, page **Parc > Sécurité du parc**). Vérifié le 20/12/2026 sur une instance GLPI
12 de test avec GRC 2.114.0 (`ScannerImport::importFile`, puis import supprimé) :

| Fichier | Constats | Hôtes | Écartés (information, corrigés) | Gravités |
|---|---|---|---|---|
| `nessus-boutique.nessus` | 26 | 1 | 23 | 2 critiques, 10 élevés, 13 moyens, 1 faible |
| `qualys-demo.xml` | 92 | 7 | 209 | 1 critique, 1 élevé, 90 moyens |

## Importer pas à pas

1. Dans GLPI, ouvrez **Parc > Sécurité du parc**, carte **Vulnérabilités**, puis **Rapports des
   scanners de vulnérabilités**.
2. Choisissez `nessus-boutique.nessus` ou `qualys-demo.xml` et cliquez sur **Importer** : le format
   est reconnu tout seul.
3. Les hôtes n'existent pas dans GLPI : ils apparaissent dans **Hôtes analysés non rattachés à un
   ordinateur**. Pour tester le rattachement, créez un ordinateur de test avec l'adresse `192.0.2.10`
   (Nessus) ou `192.0.2.43` (Qualys) avant l'import, ou rattachez l'hôte à la main.
4. Pour nettoyer : supprimez l'import dans l'**Historique des imports** (ses constats partent avec
   lui), puis les ordinateurs de test.

## Régénérer

```bash
samples/scanners/recuperer.sh
```

curl et sed GNU requis (Git Bash convient), accès Internet.
