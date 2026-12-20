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

**Pas encore importable** : vérifié le 20/12/2026, le CSV commun du plugin refuse ce fichier avec
`missing_columns` (`date`, `provider`, `cost`), car il ne connaît pas les noms de colonnes FOCUS.
La prise en charge est demandée dans parime/glpi-finops#105 ; ce fichier sert de jeu de test.

## Importer pas à pas (une fois parime/glpi-finops#105 livrée)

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
