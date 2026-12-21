# Coûts Azure : exports Cost Management « Cost and usage details » fictifs

Azure est payant : ces deux fichiers sont **construits à la main d'après la documentation
officielle de Microsoft**, aucune colonne n'est devinée. Données **fictives** : société
« Societe Demo », abonnement `11111111-1111-1111-1111-111111111111`, compte de facturation
`1234567`, groupes de ressources, machines et disques inventés.

| Fichier | Export | Ce qu'il montre |
| --- | --- | --- |
| `azure-ea-actual-sample.csv` | Enterprise Agreement, **coût réel** (« Cost and usage details (actual) ») | usage à la demande, usage couvert par une réservation (coût 0 en coût réel), achat de la réservation (`ChargeType` Purchase, `MeterCategory` unassigned), disque, ligne d'arrondi `RoundingAdjustment` sans date ni abonnement |
| `azure-mca-amortized-sample.csv` | Microsoft Customer Agreement, **coût amorti** (« Cost and usage details (amortized) ») | usage couvert par un plan d'économies (coût amorti), heures inutilisées (`UnusedSavingsPlan`), disque ; noms de colonnes en camelCase comme dans le schéma MCA, colonne `provider` |

Documentation :

- champs : https://learn.microsoft.com/en-us/azure/cost-management-billing/automate/understand-usage-details-fields ;
- schéma EA : https://learn.microsoft.com/en-us/azure/cost-management-billing/dataset-schema/cost-usage-details-ea ;
- schéma MCA : https://learn.microsoft.com/en-us/azure/cost-management-billing/dataset-schema/cost-usage-details-mca ;
- coût réel et amorti : https://learn.microsoft.com/en-us/azure/cost-management-billing/reservations/understand-reserved-instance-usage-ea
  et https://learn.microsoft.com/en-us/azure/cost-management-billing/savings-plan/utilization-cost-reports ;
- types d'export, CSV et gzip : https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-improved-exports .

Un vrai export a 59 (EA) ou 67 (MCA) colonnes ; seules celles utiles à l'import sont reprises.
La documentation ne fixe ni la forme des dates dans le CSV ni celle des étiquettes : le fichier
EA utilise MM/JJ/AAAA (l'ordre se déduit du 14 et du 15), le fichier MCA AAAA-MM-JJ ; les
étiquettes sont des objets JSON, la forme que la documentation donne pour l'export FOCUS. Totaux
attendus : 163,545666 EUR (EA) et 0,60 EUR (MCA).

## Pour quel import

Plugin **FinOps** (glpi-finops), import des coûts (**Gestion > FinOps > Import**, lecteur
`src/Import/CsvCostParser.php` et `src/Import/AzureCostFormat.php`), reconnu depuis
FinOps 0.9.0 (parime/glpi-finops#4, PR parime/glpi-finops#108). Les versions plus anciennes refusent ces
fichiers avec `missing_columns`. Le coût importé est `CostInBillingCurrency`, le fournisseur
`azure`.

## Importer pas à pas

1. **Gestion > FinOps > Import** : choisissez l'entité, déposez `azure-ea-actual-sample.csv` (ou
   sa version compressée, `gzip -k azure-ea-actual-sample.csv`), cliquez sur **Aperçu** : le badge
   **Export Azure, coût réel** s'affiche, 5 lignes nouvelles.
2. Cliquez sur **Importer les nouvelles lignes**. Faites de même avec
   `azure-mca-amortized-sample.csv` (badge **Export Azure, coût amorti**, 3 lignes).
3. **Gestion > FinOps > Coûts** : colonne `azure`, devise EUR.
4. Pour nettoyer : supprimez les imports dans le journal en bas de la page d'import.

En vrai, pour une même période, importez l'export du coût réel **ou** celui du coût amorti, pas
les deux : les engagements seraient comptés deux fois. Ici, ce sont deux comptes fictifs
distincts.

Tout le dossier `samples/` s'importe aussi d'un coup avec [../../importer.sh](../../importer.sh).
