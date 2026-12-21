# Coûts cloud : échantillon FOCUS 1.0

Échantillon **officiel** de la FinOps Foundation, repris sans modification de
https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data (fichier
`FOCUS-1.0/focus_sample.csv`, commit épinglé dans [recuperer.sh](recuperer.sh)).

- **Licence** : Creative Commons Attribution 4.0 International (CC BY 4.0),
  https://creativecommons.org/licenses/by/4.0/ . Attribution : « FOCUS Sample Data », FinOps
  Foundation, FinOps Open Cost and Usage Specification.
- **Données** : 1 000 lignes de facturation AWS, Google Cloud, Microsoft et Oracle, **anonymisées
  par l'éditeur** (« anonymized real world FOCUS data », README du dépôt d'origine) : comptes,
  ressources et noms d'organisation sont fictifs ou brouillés.
- **Format** : FOCUS 1.0, https://focus.finops.org/focus-specification/ (colonnes
  `ChargePeriodStart`, `ProviderName`, `BilledCost`, `EffectiveCost`, `BillingCurrency`,
  `ServiceName`, `ResourceId`, `SubAccountId`, `Tags`...).

## Pour quel import

Plugin **FinOps** (glpi-finops), import des coûts (**Gestion > FinOps > Import**, lecteur
`src/Import/CsvCostParser.php`).

FOCUS est reconnu depuis FinOps 0.9.0 (parime/glpi-finops#105 ; les versions plus anciennes
refusent ce fichier avec `missing_columns`). Import réel vérifié le 21/12/2026 sur une instance
GLPI 12 de test avec la branche dev de FinOps qui a donné la 0.9.0, par [../importer.sh](../importer.sh) : format reconnu « focus », 1 000 lignes créées,
aucune rejetée ; relancé, 1 000 lignes déjà connues et aucune créée ; puis tout supprimé.

## Importer pas à pas

1. **Gestion > FinOps > Import** : choisissez l'entité, déposez `focus-1.0-sample.csv`, cliquez
   sur **Aperçu**.
2. Vérifiez le nombre de lignes nouvelles et rejetées, puis cliquez sur **Importer les nouvelles
   lignes**.
3. **Gestion > FinOps > Coûts** : une table par devise, les fournisseurs en colonnes.
4. Pour nettoyer : supprimez l'import dans le journal en bas de la page d'import (ses lignes
   partent avec lui).

## Régénérer

```bash
samples/finops/recuperer.sh
```

curl requis, accès Internet.
