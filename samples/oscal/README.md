# OSCAL : catalogue et profil NIST SP 800-53 rév. 5 (ligne de base LOW)

Fichiers **officiels** du NIST, repris sans modification de https://github.com/usnistgov/oscal-content
(commit `f0de6d8d8c059d374f15e0ae07508d82e370fc1d`, dossier `nist.gov/SP800-53/rev5/json/`).
Licence : œuvre du gouvernement des États-Unis, domaine public, et CC0 1.0 dans le monde entier.
Ils ne contiennent aucune donnée de personne ni de système.

| Fichier | Modèle OSCAL | Contenu |
|---|---|---|
| `NIST_SP-800-53_rev5_LOW-baseline-resolved-profile_catalog-min.json` | catalogue (OSCAL 1.2.3, JSON compact) | SP 800-53 rév. 5.2.0, les 149 mesures de la ligne de base LOW (profil déjà résolu) |
| `NIST_SP-800-53_rev5_LOW-baseline_profile.json` | profil (OSCAL 1.2.3) | ligne de base LOW : 149 mesures retenues |

Documentation du format : https://pages.nist.gov/OSCAL-Reference/models/v1.2.3/catalog/ et
https://pages.nist.gov/OSCAL-Reference/models/v1.2.3/profile/json-reference/ .

Le catalogue complet (`NIST_SP-800-53_rev5_catalog.json`, 10 Mo) n'est pas copié : le catalogue
résolu de la ligne de base LOW suffit à tester l'import et pèse 1,2 Mo.

## Pour quel import

Plugin **GRC** (glpi-iso27001-management) :
- catalogue : référentiel personnalisé importé depuis OSCAL (issue parime/glpi-iso27001-management#1369,
  `src/Services/Oscal/OscalCatalogImport.php`) ;
- profil : application d'un profil OSCAL (issue parime/glpi-iso27001-management#1382,
  `src/Services/Oscal/OscalProfileImport.php`).

Vérifié le 20/12/2026 sur une instance GLPI 12 de test avec GRC 2.114.0 : le catalogue passe le
contrôle au schéma officiel du NIST et donne 149 exigences sans erreur ; le profil est lu et résolu
sans erreur. Ces deux lectures n'enregistrent rien.

## Importer pas à pas

1. Ouvrez **Configuration > Plugins > GRC Manager**, onglet **Référentiels**, bloc **Créer ou
   importer un référentiel personnalisé**.
2. Choisissez le fichier du catalogue dans **Fichier CSV ou OSCAL**, laissez le nom et la version
   vides, cliquez sur **Analyser le fichier**, puis sur **Confirmer l'import**.
3. Même onglet, bloc **Appliquer un profil OSCAL** : choisissez le référentiel créé et le fichier
   du profil, cliquez sur **Analyser le profil**, puis sur **Appliquer le profil**. Toutes les
   mesures sont retenues (le catalogue est déjà celui de la ligne de base LOW).
4. Pour nettoyer : supprimez le référentiel personnalisé de test.

## Régénérer

```bash
samples/oscal/recuperer.sh
```

curl requis, accès Internet.
