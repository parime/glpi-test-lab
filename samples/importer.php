<?php

/**
 * Importe les fichiers d'exemple de samples/ dans une instance GLPI de test, par le code d'import
 * des plugins (aucun SQL écrit ici), ou supprime tout ce qu'un import précédent a créé.
 *
 * Lancé par samples/importer.sh dans le conteneur GLPI, sous l'utilisateur du serveur web :
 *   php importer.php importer|nettoyer <dossier des fichiers d'exemple>
 *
 * Tout est créé dans une entité dédiée (ENTITE), sous-entité de la racine, avec des noms qui
 * commencent par PREFIXE : le nettoyage retrouve ses objets par cette entité et ce préfixe, sans
 * fichier d'état. Un import absent de la version déployée d'un plugin est signalé « ignoré ».
 * Données fictives uniquement (voir les README de samples/). Issue #11 de glpi-test-lab.
 */

declare(strict_types=1);

const ENTITE = 'Labo : fichiers d\'exemple';
const PREFIXE = 'Labo samples : ';
const RACINE_GLPI = '/var/www/glpi';

/** Lignes du bilan : fichier, import, éléments, état (OK, ÉCHEC, IGNORÉ). */
$bilan = [];

function noter(string $fichier, string $import, string $elements, string $etat): void
{
    global $bilan;
    $bilan[] = [$fichier, $import, $elements, $etat];
    // Avancement au fil de l'eau (le bilan aligné vient à la fin).
    fwrite(STDERR, "  $fichier : $etat\n");
}

/** Démarre GLPI comme bin/console (noyau Symfony), puis ouvre une session super-admin « glpi ». */
function demarrerGlpi(): void
{
    require RACINE_GLPI . '/vendor/autoload.php';
    $kernel = new \Glpi\Kernel\Kernel('production');
    // Le code de GLPI cherche le noyau dans la variable globale $kernel.
    $GLOBALS['kernel'] = $kernel;
    $kernel->boot();

    $user = new \User();
    if (!$user->getFromDBbyName('glpi')) {
        fwrite(STDERR, "Compte « glpi » introuvable sur cette instance.\n");
        exit(2);
    }
    $auth = new \Auth();
    $auth->auth_succeded = true;
    $auth->user = $user;
    \Session::init($auth);
    \Session::changeActiveEntities(0, true);
}

function pluginActif(string $plugin): bool
{
    return \Plugin::isPluginActive($plugin);
}

/** Identifiant de l'entité dédiée, 0 si elle n'existe pas. */
function entiteDediee(): int
{
    $entity = new \Entity();
    return $entity->getFromDBByCrit(['name' => ENTITE, 'entities_id' => 0]) ? (int) $entity->getID() : 0;
}

/** Crée l'entité dédiée si besoin et la rend active (avec les droits de la session). */
function preparerEntite(): int
{
    $id = entiteDediee();
    if ($id === 0) {
        $id = (int) (new \Entity())->add([
            'name'        => ENTITE,
            'entities_id' => 0,
            'comment'     => 'Créée par samples/importer.sh de glpi-test-lab (données fictives).',
        ]);
    }
    if ($id <= 0) {
        fwrite(STDERR, "Création de l'entité « " . ENTITE . " » impossible.\n");
        exit(2);
    }
    // Recharge les entités de la session pour y inclure la nouvelle, puis la rend active.
    \Session::changeProfile((int) $_SESSION['glpiactiveprofile']['id']);
    \Session::changeActiveEntities($id, false);

    return $id;
}

/** Application de rattachement (créée si besoin) dans l'entité dédiée. */
function application(int $entite, string $nom): int
{
    $appliance = new \Appliance();
    if ($appliance->getFromDBByCrit(['name' => PREFIXE . $nom, 'entities_id' => $entite])) {
        return (int) $appliance->getID();
    }

    return (int) $appliance->add(['name' => PREFIXE . $nom, 'entities_id' => $entite]);
}

function etatErreur(string $erreur): string
{
    return $erreur === '' ? 'OK' : 'ÉCHEC (' . $erreur . ')';
}

// ---------------------------------------------------------------- Imports de GRC.

function importerIac(int $entite, string $dossier): void
{
    $classe = \GlpiPlugin\Grcmanager\IacScan::class;
    $fichiers = ['checkov.sarif', 'kics.json', 'kics.sarif', 'trivy-config.json'];
    if (!class_exists($classe) || !method_exists($classe, 'importFile')) {
        foreach ($fichiers as $f) {
            noter("iac/$f", 'GRC, analyses IaC', '-', 'IGNORÉ (import absent de cette version de GRC)');
        }
        return;
    }
    foreach ($fichiers as $f) {
        // Une application par rapport : deux rapports du même outil se suivraient sinon.
        $app = application($entite, 'IaC ' . $f);
        $r = $classe::importFile($app, "$dossier/iac/$f", $f);
        noter("iac/$f", 'GRC, analyses IaC', $r['findings'] . ' constats', etatErreur((string) $r['error']));
    }
}

function importerSbomVex(int $entite, string $dossier): void
{
    $classe = \GlpiPlugin\Grcmanager\ProductSbom::class;
    $sboms = [
        // fichier SBOM => [application, version, document VEX éventuel]
        'boutique-web.cdx.json'      => ['Boutique web', '1.0.0', 'boutique-web.openvex.json'],
        'api-commandes.cdx.json'     => ['API commandes', '1.0.0', ''],
        'portail-php.spdx.json'      => ['Portail PHP', '1.0.0', ''],
        'laravel-7.12.0.cdx.json'    => ['Laravel', '7.12.0', ''],
        'example-app.cdx.json'       => ['Example app', '1.0.0', 'example-app.cdx-vex.json'],
        'acme-application.spdx.json' => ['Acme', '2.3', ''],
        'hello-server.spdx.json'     => ['Hello server', '0.1.0', ''],
    ];
    if (!class_exists($classe) || !method_exists($classe, 'importSbom')) {
        noter('sbom/*, vex/*', 'GRC, SBOM et VEX', '-', 'IGNORÉ (import absent de cette version de GRC)');
        return;
    }
    foreach ($sboms as $f => [$nom, $version, $vex]) {
        if (!is_file("$dossier/sbom/$f")) {
            noter("sbom/$f", 'GRC, SBOM', '-', 'IGNORÉ (fichier absent)');
            continue;
        }
        $app = application($entite, $nom);
        $r = $classe::importSbom($app, $version, (string) file_get_contents("$dossier/sbom/$f"), $f);
        noter(
            "sbom/$f",
            'GRC, SBOM',
            ($r['components'] ?? 0) . ' composants, ' . ($r['vulnerabilities'] ?? 0) . ' vulnérabilités',
            etatErreur((string) $r['error'])
        );
        if ($vex !== '' && $r['error'] === '') {
            $v = $classe::importVex($app, $version, (string) file_get_contents("$dossier/vex/$vex"));
            noter("vex/$vex", 'GRC, VEX', ($v['statements'] ?? 0) . ' déclarations', etatErreur((string) $v['error']));
        }
    }
}

function importerScanners(int $entite, string $dossier): void
{
    $classe = \GlpiPlugin\Grcmanager\ScannerImport::class;
    if (!class_exists($classe) || !method_exists($classe, 'importFile')) {
        noter('scanners/*', 'GRC, scanners', '-', 'IGNORÉ (import absent de cette version de GRC)');
        return;
    }
    \Session::changeActiveEntities($entite, false);
    foreach (['nessus-boutique.nessus', 'qualys-demo.xml'] as $f) {
        $r = $classe::importFile("$dossier/scanners/$f", $f);
        $etat = etatErreur((string) $r['error']);
        if ($r['error'] === '' && !empty($r['replayed'])) {
            $etat = 'OK (déjà importé)';
        }
        noter("scanners/$f", 'GRC, scanners', $r['findings'] . ' constats, ' . $r['hosts'] . ' hôtes', $etat);
    }
}

function importerOscal(string $dossier): void
{
    $framework = \GlpiPlugin\Grcmanager\CustomFramework::class;
    $catalogue = \GlpiPlugin\Grcmanager\Services\Oscal\OscalCatalogImport::class;
    $profil = \GlpiPlugin\Grcmanager\Services\Oscal\OscalProfileImport::class;
    $sync = \GlpiPlugin\Grcmanager\Services\Control\CustomFrameworkSync::class;
    $fCat = 'NIST_SP-800-53_rev5_LOW-baseline-resolved-profile_catalog-min.json';
    $fProf = 'NIST_SP-800-53_rev5_LOW-baseline_profile.json';
    if (!class_exists($catalogue) || !class_exists($sync) || !method_exists($framework, 'applyPlan')) {
        noter("oscal/$fCat", 'GRC, catalogue OSCAL', '-', 'IGNORÉ (import absent de cette version de GRC)');
        return;
    }
    $nom = PREFIXE . 'NIST SP 800-53 LOW';
    $item = new $framework();
    $id = $item->getFromDBByCrit(['name' => $nom]) ? (int) $item->getID() : 0;
    $lu = $catalogue::parse((string) file_get_contents("$dossier/oscal/$fCat"), $framework::annexACodes(), $fCat);
    if ($lu['errors'] !== [] || $lu['rows'] === []) {
        noter("oscal/$fCat", 'GRC, catalogue OSCAL', '-', 'ÉCHEC (' . json_encode($lu['errors'][0] ?? 'vide') . ')');
        return;
    }
    if ($id === 0) {
        $id = (int) $item->add([
            'name'        => $nom,
            'version'     => (string) $lu['version'],
            'source'      => 'NIST, usnistgov/oscal-content',
            'users_id'    => \Session::getLoginUserID(),
            'date_import' => $_SESSION['glpi_currenttime'],
        ]);
    }
    $plan = $sync::plan($framework::getExistingForSync($id), $lu['rows']);
    $framework::applyPlan($id, $plan);
    noter("oscal/$fCat", 'GRC, catalogue OSCAL', count($lu['rows']) . ' exigences', $id > 0 ? 'OK' : 'ÉCHEC');

    if (!class_exists($profil) || !method_exists($framework, 'applyProfile')) {
        noter("oscal/$fProf", 'GRC, profil OSCAL', '-', 'IGNORÉ (import absent de cette version de GRC)');
        return;
    }
    $p = $profil::resolve([['name' => $fProf, 'content' => (string) file_get_contents("$dossier/oscal/$fProf")]]);
    if (($p['errors'] ?? []) !== []) {
        noter("oscal/$fProf", 'GRC, profil OSCAL', '-', 'ÉCHEC (' . json_encode($p['errors'][0]) . ')');
        return;
    }
    $applique = $framework::applyProfile($id, $p);
    $resume = is_array($applique['summary'] ?? null)
        ? ($applique['summary']['selected'] ?? '?') . ' mesures retenues, ' . ($applique['summary']['excluded'] ?? '?') . ' exclues'
        : 'appliqué';
    noter("oscal/$fProf", 'GRC, profil OSCAL', (string) $resume, $applique !== null ? 'OK' : 'ÉCHEC');
}

// ---------------------------------------------------------------- Import de FinOps.

/** Fichiers de coûts, dans l'ordre d'import => issue de glpi-finops qui a apporté leur format. */
const FICHIERS_FINOPS = [
    'focus-1.0-sample.csv'              => 'FOCUS, glpi-finops#105',
    'aws-cur/aws-cur-legacy-sample.csv' => 'AWS CUR, glpi-finops#3',
    'aws-cur/aws-cur-2.0-sample.csv'    => 'AWS CUR, glpi-finops#3',
    // Un seul des deux exports Azure par période en vrai ; ici deux périmètres fictifs distincts.
    'azure/azure-ea-actual-sample.csv'     => 'Azure Cost Management, glpi-finops#4',
    'azure/azure-mca-amortized-sample.csv' => 'Azure Cost Management, glpi-finops#4',
];

function importerFinops(int $entite, string $dossier): void
{
    $parser = \GlpiPlugin\Finops\Import\CsvCostParser::class;
    $importer = \GlpiPlugin\Finops\Import\CostImporter::class;
    foreach (FICHIERS_FINOPS as $f => $format) {
        if (!pluginActif('finops') || !class_exists($parser) || !class_exists($importer)) {
            noter("finops/$f", 'FinOps, coûts', '-', 'IGNORÉ (plugin FinOps absent ou inactif)');
            continue;
        }
        $lu = (new $parser())->parseFile("$dossier/finops/$f");
        if (($lu['fatal'] ?? '') !== '') {
            $etat = ($lu['fatal'] === 'missing_columns')
                ? "IGNORÉ (format non reconnu par cette version de FinOps : $format)"
                : 'ÉCHEC (' . $lu['fatal'] . ')';
            noter("finops/$f", 'FinOps, coûts', '-', $etat);
            continue;
        }
        $r = (new $importer())->import($lu, $entite, basename($f), (string) ($lu['format'] ?? 'csv'));
        noter(
            "finops/$f",
            'FinOps, coûts (' . ($lu['format'] ?? 'csv') . ')',
            $r['created'] . ' lignes créées, ' . $r['known'] . ' déjà connues, ' . $r['rejected'] . ' rejetées',
            $r['import'] > 0 ? 'OK' : 'ÉCHEC'
        );
    }
}

// ---------------------------------------------------------------- Import de Docker Inventory.

/** Rapports d'analyse d'images (Trivy, Grype), dans l'ordre d'import. */
const RAPPORTS_IMAGES = [
    'trivy-alpine-3.19.0.json',
    'grype-alpine-3.19.0.json',
    'trivy-nginx-1.25.3-alpine.json',
    'grype-nginx-1.25.3-alpine.json',
];

function importerImages(int $entite, string $dossier): void
{
    $classe = \GlpiPlugin\Dockerinventory\ImageScan::class;
    if (!pluginActif('dockerinventory') || !class_exists($classe) || !method_exists($classe, 'import')) {
        foreach (RAPPORTS_IMAGES as $f) {
            noter("images/$f", 'Docker Inventory, analyses d\'images', '-', 'IGNORÉ (plugin absent, inactif ou sans import d\'analyses)');
        }
        return;
    }
    \Session::changeActiveEntities($entite, false);
    foreach (RAPPORTS_IMAGES as $f) {
        // Une analyse par image, tag et empreinte : le rapport de Grype remplace celui de Trivy
        // pour la même image (comportement du plugin).
        $r = $classe::import((string) file_get_contents("$dossier/images/$f"), $f);
        noter(
            "images/$f",
            'Docker Inventory, analyses d\'images',
            preg_replace('/^[^:]*: /', '', strip_tags((string) $r['message'])),
            $r['ok'] ? 'OK' : 'ÉCHEC (' . strip_tags((string) $r['message']) . ')'
        );
    }
}

// ---------------------------------------------------------------- Nettoyage.

/**
 * Supprime, par les API des plugins et de GLPI, tout ce que l'import a créé : objets de l'entité
 * dédiée, référentiel OSCAL au préfixe du labo, puis l'entité elle-même.
 */
function nettoyer(): void
{
    $entite = entiteDediee();
    if ($entite > 0) {
        \Session::changeProfile((int) $_SESSION['glpiactiveprofile']['id']);
        \Session::changeActiveEntities($entite, false);
        nettoyerGrc($entite);
        nettoyerFinops($entite);
        nettoyerImages($entite);
    }
    nettoyerOscal();
    if ($entite > 0) {
        \Session::changeActiveEntities(0, true);
        $ok = (new \Entity())->delete(['id' => $entite], true);
        noter('-', 'Entité « ' . ENTITE . ' »', '-', $ok ? 'SUPPRIMÉE' : 'ÉCHEC (entité non vide ?)');
    } else {
        noter('-', 'Entité « ' . ENTITE . ' »', '-', 'ABSENTE (rien à supprimer)');
    }
}

function nettoyerGrc(int $entite): void
{
    $scanner = \GlpiPlugin\Grcmanager\ScannerImport::class;
    if (class_exists($scanner) && method_exists($scanner, 'deleteImport')) {
        $n = 0;
        foreach ($scanner::imports(['entities_id' => $entite]) as $import) {
            $n += $scanner::deleteImport((int) $import['id']) ? 1 : 0;
        }
        noter('scanners/*', 'GRC, imports de scanners', $n . ' supprimés', 'OK');
    }
    $sbom = \GlpiPlugin\Grcmanager\ProductSbom::class;
    $iac = \GlpiPlugin\Grcmanager\IacScan::class;
    $appliance = new \Appliance();
    $n = 0;
    foreach ($appliance->find(['entities_id' => $entite, 'name' => ['LIKE', PREFIXE . '%']]) as $row) {
        $id = (int) $row['id'];
        if (class_exists($iac) && method_exists($iac, 'deleteResults')) {
            foreach (['checkov', 'kics', 'trivy'] as $outil) {
                $iac::deleteResults($id, $outil);
            }
        }
        if (class_exists($sbom) && method_exists($sbom, 'deleteSbom')) {
            foreach ($sbom::sboms($id) as $s) {
                $sbom::deleteSbom((int) $s['id']);
            }
            foreach ($sbom::statements($id) as $st) {
                $sbom::deleteStatement((int) $st['id']);
            }
        }
        $n += $appliance->delete(['id' => $id], true) ? 1 : 0;
    }
    noter('iac/*, sbom/*, vex/*', 'GRC, applications de test (SBOM, VEX, IaC)', $n . ' supprimées', 'OK');
}

function nettoyerImages(int $entite): void
{
    $classe = \GlpiPlugin\Dockerinventory\ImageScan::class;
    if (!pluginActif('dockerinventory') || !class_exists($classe) || !method_exists($classe, 'remove')) {
        return;
    }
    $n = 0;
    foreach ((new $classe())->find(['entities_id' => $entite]) as $row) {
        $n += $classe::remove((int) $row['id']) ? 1 : 0;
    }
    noter('images/*', 'Docker Inventory, analyses d\'images', $n . ' supprimées', 'OK');
}

function nettoyerFinops(int $entite): void
{
    $import = \GlpiPlugin\Finops\CostImport::class;
    $resource = \GlpiPlugin\Finops\Resource::class;
    if (!pluginActif('finops') || !class_exists($import)) {
        return;
    }
    $item = new $import();
    $n = 0;
    foreach ($item->find(['entities_id' => $entite]) as $row) {
        $n += $item->delete(['id' => (int) $row['id']], true) ? 1 : 0;
    }
    $r = 0;
    if (class_exists($resource)) {
        $res = new $resource();
        foreach ($res->find(['entities_id' => $entite]) as $row) {
            $r += $res->delete(['id' => (int) $row['id']], true) ? 1 : 0;
        }
    }
    noter('finops/*', 'FinOps, imports et ressources', "$n imports, $r ressources supprimés", 'OK');
}

function nettoyerOscal(): void
{
    $framework = \GlpiPlugin\Grcmanager\CustomFramework::class;
    if (!class_exists($framework)) {
        return;
    }
    $item = new $framework();
    $n = 0;
    foreach ($item->find(['name' => ['LIKE', PREFIXE . '%']]) as $row) {
        $n += $item->delete(['id' => (int) $row['id']], true) ? 1 : 0;
    }
    noter('oscal/*', 'GRC, référentiels OSCAL de test', $n . ' supprimés', 'OK');
}

// ---------------------------------------------------------------- Programme.

$action = $argv[1] ?? '';
$dossier = rtrim($argv[2] ?? '', '/');
if (!in_array($action, ['importer', 'nettoyer'], true) || ($action === 'importer' && !is_dir($dossier))) {
    fwrite(STDERR, "Usage : php importer.php importer|nettoyer <dossier samples>\n");
    exit(2);
}

demarrerGlpi();
if (!pluginActif('grcmanager')) {
    noter('-', 'GRC', '-', 'IGNORÉ (plugin GRC absent ou inactif)');
}

if ($action === 'importer') {
    $entite = preparerEntite();
    if (pluginActif('grcmanager')) {
        importerIac($entite, $dossier);
        importerSbomVex($entite, $dossier);
        importerScanners($entite, $dossier);
        importerOscal($dossier);
    }
    importerFinops($entite, $dossier);
    importerImages($entite, $dossier);
} else {
    nettoyer();
}

$largeurs = [0, 0, 0];
foreach ($bilan as $ligne) {
    for ($i = 0; $i < 3; $i++) {
        $largeurs[$i] = max($largeurs[$i], mb_strlen($ligne[$i]));
    }
}
$echecs = 0;
foreach ($bilan as $ligne) {
    $cols = [];
    for ($i = 0; $i < 3; $i++) {
        $cols[] = $ligne[$i] . str_repeat(' ', $largeurs[$i] - mb_strlen($ligne[$i]));
    }
    echo implode(' | ', $cols) . ' | ' . $ligne[3] . "\n";
    $echecs += str_starts_with($ligne[3], 'ÉCHEC') ? 1 : 0;
}
echo $echecs === 0 ? "Bilan : aucun échec.\n" : "Bilan : $echecs échec(s).\n";
exit($echecs === 0 ? 0 : 1);
