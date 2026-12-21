# Coûts AWS : rapports Cost and Usage Report (CUR) fictifs

AWS est payant : ces deux fichiers sont **construits à la main d'après la documentation
officielle d'AWS**, aucune colonne n'est devinée. Données **fictives** : comptes d'exemple de la
documentation AWS (`111122223333` payeur, `444455556666` consommateur), identifiants de ressources
et propriétaires inventés.

| Fichier | Format | Documentation |
| --- | --- | --- |
| `aws-cur-legacy-sample.csv` | CUR historique (« legacy »), en-têtes `catégorie/Colonne`, une colonne par étiquette | https://docs.aws.amazon.com/cur/latest/userguide/data-dictionary.html |
| `aws-cur-2.0-sample.csv` | CUR 2.0 d'AWS Data Exports (table `COST_AND_USAGE_REPORT`), en-têtes en snake_case | https://docs.aws.amazon.com/cur/latest/userguide/table-dictionary-cur2.html |

Colonnes reprises des pages :

- CUR historique : identité https://docs.aws.amazon.com/cur/latest/userguide/identity-columns.html,
  ligne https://docs.aws.amazon.com/cur/latest/userguide/Lineitem-columns.html, produit
  https://docs.aws.amazon.com/cur/latest/userguide/product-columns.html, étiquettes
  https://docs.aws.amazon.com/cur/latest/userguide/resource-tags-columns.html
  (`resourceTags/user:owner`, `resourceTags/user:purpose`, `resourceTags/aws:s3:BucketName`) ;
- CUR 2.0 : facture https://docs.aws.amazon.com/cur/latest/userguide/table-dictionary-cur2-bill.html,
  ligne https://docs.aws.amazon.com/cur/latest/userguide/table-dictionary-cur2-line-item.html,
  produit https://docs.aws.amazon.com/cur/latest/userguide/table-dictionary-cur2-product.html.

Les types de ligne (`LineItemType`) sont ceux de la documentation : `Usage`,
`SavingsPlanCoveredUsage` et sa ligne `SavingsPlanNegation` qui l'annule, `Tax`, `Credit`. Total
attendu : 0,13214 USD pour le CUR historique, 0,0821 USD pour le CUR 2.0. Les dates suivent le
format documenté `YYYY-MM-DDTHH:mm:ssZ`. Un vrai CUR a bien plus de colonnes ; seules celles-ci
sont utiles à l'import.

## Pour quel import

Plugin **FinOps** (glpi-finops), import des coûts (**Gestion > FinOps > Import**, lecteur
`src/Import/CsvCostParser.php` et `src/Import/AwsCurFormat.php`), reconnu depuis
FinOps 0.9.0 (parime/glpi-finops#3, PR parime/glpi-finops#107). Les versions plus anciennes refusent ces
fichiers avec `missing_columns`. Le fournisseur importé est `aws`, le coût `UnblendedCost` ; les
étiquettes du CUR historique sont reprises sans le préfixe `user:`.

## Importer pas à pas

1. **Gestion > FinOps > Import** : choisissez l'entité, déposez `aws-cur-legacy-sample.csv` (ou
   le même fichier compressé, `gzip -k aws-cur-legacy-sample.csv` donne un `.csv.gz` comme ceux
   livrés par AWS), cliquez sur **Aperçu** : le badge **Format AWS CUR** s'affiche.
2. Vérifiez 5 lignes nouvelles et aucune rejetée, puis cliquez sur **Importer les nouvelles
   lignes**. Recommencez avec `aws-cur-2.0-sample.csv` (4 lignes).
3. **Gestion > FinOps > Coûts** : colonne `aws`, devise USD.
4. Pour nettoyer : supprimez les imports dans le journal en bas de la page d'import.

Tout le dossier `samples/` s'importe aussi d'un coup avec [../../importer.sh](../../importer.sh).
