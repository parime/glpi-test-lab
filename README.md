# glpi-test-lab

[![Licence: GPLv3](https://img.shields.io/badge/licence-GPLv3-blue)](LICENSE) [![CI](https://img.shields.io/github/actions/workflow/status/parime/glpi-test-lab/ci.yml?branch=main&label=CI)](https://github.com/parime/glpi-test-lab/actions/workflows/ci.yml) [![Barrière qualité](https://sonarcloud.io/api/project_badges/measure?project=parime_glpi-test-lab&metric=alert_status)](https://sonarcloud.io/summary/new_code?id=parime_glpi-test-lab) [![Couverture](https://sonarcloud.io/api/project_badges/measure?project=parime_glpi-test-lab&metric=coverage)](https://sonarcloud.io/summary/new_code?id=parime_glpi-test-lab) [![Sécurité](https://sonarcloud.io/api/project_badges/measure?project=parime_glpi-test-lab&metric=security_rating)](https://sonarcloud.io/summary/new_code?id=parime_glpi-test-lab) [![Fiabilité](https://sonarcloud.io/api/project_badges/measure?project=parime_glpi-test-lab&metric=reliability_rating)](https://sonarcloud.io/summary/new_code?id=parime_glpi-test-lab) [![Maintenabilité](https://sonarcloud.io/api/project_badges/measure?project=parime_glpi-test-lab&metric=sqale_rating)](https://sonarcloud.io/summary/new_code?id=parime_glpi-test-lab)

Infrastructure de test des plugins GLPI de parime, **reproductible et versionnée** : instances
GLPI 11 et 12, puis (lots suivants) les logiciels que les connecteurs des plugins interrogent
(Portainer, What's Up Docker, Harbor, Forgejo, Zabbix, Wazuh, FreePBX, Active Directory, pfSense…).
Plan d'ensemble : issue #1. Toutes les données sont fictives.

## Principes

- **Tout en code** : un fichier de stack par brique (`stack/`), une commande unique (`lab`), des
  listes déclaratives (`instances.txt`, `profiles.txt`). Rien n'est monté à la main.
- **Uniquement des logiciels gratuits** : logiciels open source, versions d'évaluation gratuites ou
  offres gratuites. Aucune licence payante ni service cloud payant.
- **Par profils** : on ne démarre que les briques utiles au test en cours (la machine a 32 Go de RAM,
  partagés avec le reste).
- **Tout sur F:** : les données vivantes sont dans des volumes Docker (disque de Docker Desktop,
  `F:\Docker`), les sauvegardes dans `F:\Dev\glpi-test-lab-data`. Rien sur C:.
- **Rien de surdimensionné** : chaque service a des limites `deploy.resources` (mémoire et CPU)
  taillées d'après les mesures, et la CI refuse un service sans limite.
- **Survit aux redémarrages** : après un redémarrage du PC ou de Docker Desktop, Swarm relance
  seul toutes les piles démarrées ; aucune commande à refaire.
- **Secrets locaux** : les mots de passe sont générés dans `.env` (ignoré par git), jamais commités.
- **Versions épinglées** : images officielles `glpi/glpi` et `mariadb` à une version précise.
- **Compatible avec l'existant** : les instances du labo se prennent avec `grc-lock.sh take-any` et
  se visent avec `G12=<instance>` dans `deploy-g12.sh` et `test-g12.sh` (voir
  [docs/compatibilite.md](docs/compatibilite.md)). Les instances g12, g12b, g12c et g12d de
  glpi-test-env ne sont pas touchées ; leur remplacement est le lot #7.

## Architecture

```
Windows 11 (Git Bash)          Docker Desktop (WSL2), Docker Swarm à un nœud
  ./lab up glpi   ───────────►  pile lab-glpi12-a : glpi (glpi/glpi:12.0.2) + db (mariadb:11.8.9)
                                pile lab-glpi12-b : glpi (glpi/glpi:12.0.2) + db
                                pile lab-glpi11-a : glpi (glpi/glpi:11.0.13) + db
  http://localhost:8101 ──────► port publié par Swarm (réseau ingress)
                                réseau overlay lab-net : toutes les briques (GLPI joint les
                                connecteurs par leur nom), un réseau privé par instance pour sa base
volumes Docker lab-<instance>_{db,var,plugins}  (disque de Docker Desktop, F:\Docker)
F:\Dev\glpi-test-lab-data\backups  ◄── ./lab backup (base SQL, /var/glpi, plugins)
```

- **Docker Swarm à un nœud** (choix de l'issue #1, détails dans [docs/architecture.md](docs/architecture.md)) :
  une pile (`docker stack`) par instance GLPI ou par brique, nommée `lab-<nom>`.
- **Une MariaDB par instance**, joignable seulement par son GLPI.
- **Ports fixes** sur localhost, par plages : [docs/ports.md](docs/ports.md).
- **Installation automatique** de GLPI par l'image officielle (comptes glpi/glpi, tech/tech,
  normal/normal, post-only/postonly), puis `lab` règle l'interface en français et l'adresse de
  l'instance.

## Instances GLPI

Déclarées dans [instances.txt](instances.txt) :

| Instance | Version | Adresse | Connexion |
|---|---|---|---|
| glpi12-a | GLPI 12.0.2 | http://localhost:8101 | glpi / glpi |
| glpi12-b | GLPI 12.0.2 | http://localhost:8102 | glpi / glpi |
| glpi11-a | GLPI 11.0.13 | http://localhost:8111 | glpi / glpi |

Ajouter une instance : une ligne dans `instances.txt` (nom, version, port libre de la plage), puis
`./lab up <nom>`.

## Profils et mémoire

Profils déclarés dans [profiles.txt](profiles.txt). Mémoire réellement utilisée, mesurée avec
`./lab mem` (détails et méthode : [docs/memoire.md](docs/memoire.md)) :

| Profil | Contenu | Au repos | GRC déployé, pages ouvertes |
|---|---|---|---|
| `glpi12-a` (une instance) | GLPI 12 + MariaDB | 265 Mio | 375 Mio |
| `glpi11` | 1 instance GLPI 11 | 210 Mio | 370 Mio |
| `glpi12` | 2 instances GLPI 12 | 530 Mio | 690 Mio |
| `glpi` | 3 instances | 740 Mio | 950 Mio |

En pratique : **0,4 Gio par instance GLPI en usage**. Limites par conteneur : GLPI 768 Mio et
1,5 cœur, MariaDB 320 Mio et 1 cœur (réglables dans `.env` : `LAB_GLPI_MEMORY`, `LAB_DB_MEMORY`).

**Disque lent** : F: est un disque dur partagé avec Docker et glpi-test-env. La première
installation d'une instance y prend de 25 à 45 minutes, l'installation des tables de GRC de 9 à
19 minutes ; ensuite les pages répondent en 1 à 2 secondes et `lab down` / `lab up` gardent tout.

## Briques Docker (profil `docker`)

Portainer, What's Up Docker 9 et 8, Harbor avec Trivy, un registre `registry:2`, Forgejo, Traefik 3
et 2. Chacun vient avec ses comptes d'API et ses données de démonstration (piles `lab-demo` et
`lab-demo-harbor`, images analysées, dépôts aux dépendances vulnérables). Les briques, leurs ports
et leurs comptes sont détaillés dans [docs/briques.md](docs/briques.md).

```sh
./lab up docker            # ou docker-leger (sans Harbor ni Forgejo), ou une brique : ./lab up wud
./lab connect glpi12-b     # connexions de l'Inventaire Docker (plugin installé au préalable)
```

## Coffre-fort de mots de passe (brique `vaultwarden`)

Vaultwarden, serveur libre compatible Bitwarden, avec une organisation factice (membres partis,
administrateur sans connexion en deux étapes, mots de passe anciens), exportée avec l'interface
officielle `bw` au format d'import des Comptes privilégiés de GRC. Détails, données et essai de
bout en bout : [docs/vaultwarden.md](docs/vaultwarden.md).

```sh
./lab up vaultwarden                     # https://localhost:8150
bash stack/vaultwarden/hook.sh export    # membres.csv et elements.csv, sans aucun secret
```

## Faux serveurs de téléphonie (briques `freepbx-api`, `asterisk-ami`, `wazo-api` et `3cx-api`)

Faux serveur de l'API GraphQL de FreePBX (jeton OAuth2 `client_credentials`, requêtes
`fetchAllExtensions`, `fetchAllCoreDevices`…), bâti sur la documentation officielle de Sangoma, pour
l'Inventaire téléphonie. Dix postes fictifs, aucune mutation, environ 13 Mio.

```sh
./lab up freepbx-api                     # http://localhost:8170, depuis GLPI http://freepbx-api:8080
python3 -m unittest discover -s stack/freepbx-api   # tests du faux serveur (aussi en CI)
```

Même principe pour l'AMI d'Asterisk (brique `asterisk-ami`, profil `telephonie-api`) : Login,
PJSIPShowEndpoints, PJSIPShowContacts et Logoff selon la documentation d'Asterisk, mêmes
extensions, 8 contacts enregistrés avec adresse IP, User-Agent et état.

```sh
./lab up asterisk-ami                    # localhost:8171 (TCP), depuis GLPI asterisk-ami:5038
```

Et pour Wazo Platform (brique `wazo-api`, profil `telephonie-api`) : jeton wazo-auth, puis
appareils, lignes et utilisateurs de wazo-confd en lecture seule, selon les spécifications OpenAPI
publiées par Wazo. Dix appareils de huit marques sur deux tenants, une ligne WebRTC sans appareil,
un appareil en attente de provisionnement ; toute écriture est refusée comme pour un compte sans
ACL d'écriture.

```sh
./lab up wazo-api                        # http://localhost:8172, depuis GLPI http://wazo-api:8080
```

Et pour 3CX (brique `3cx-api`, profil `telephonie-api`), produit payant : jeton d'un client d'API
puis postes SIP et utilisateurs de l'API de configuration (XAPI) en lecture seule, selon la
documentation officielle de 3CX et sa spécification OpenAPI (liens dans `stack/3cx-api/server.py`).
Onze postes SIP de cinq marques, dont un rattaché à une file d'attente, un sans extension et un pas
encore enregistré ; pages de 50 éléments au plus ; toute écriture est refusée (403) et comptée.

```sh
./lab up 3cx-api                         # http://localhost:8173, depuis GLPI http://3cx-api:8080
```

## Démarrage rapide

Depuis Git Bash :

```sh
cd /f/Dev/glpi-test-lab
./lab init              # .env et mots de passe, Swarm, réseau lab-net (une seule fois)
./lab up glpi           # toutes les instances GLPI (quelques minutes la première fois)
./lab status            # état, HTTP, verrous, mémoire
```

Tester un plugin sur une instance du labo, comme sur g12 :

```sh
eval "$(GRC_LOCK_LAB=1 GRC_LOCK_GLPI=11 sh /f/Dev/glpi-test-env/tools/grc-lock.sh take-any)"   # G12=glpi11-a
cd /f/Dev/glpi-test-env && REPO_OVERRIDE=<worktree> sh deploy-g12.sh grcmanager
sh /f/Dev/glpi-test-env/tools/grc-lock.sh release "$G12"
```

## Commande `lab`

| Commande | Effet |
|---|---|
| `./lab init` | crée `.env` (mots de passe), active Swarm si besoin, crée le réseau `lab-net` |
| `./lab up <profil…>` | démarre des profils, briques ou instances, attend l'installation de GLPI |
| `./lab down [--force] [<profil…>]` | arrête (tout le labo sans argument) ; les données restent |
| `./lab status` | instances (version, adresse, HTTP, verrou, mémoire) et autres briques |
| `./lab reset [--force] <instance>` | réinstalle l'instance de zéro (base, fichiers et plugins effacés) |
| `./lab logs <instance\|brique> [service] [--follow]` | journaux |
| `./lab list` | profils, instances et briques |
| `./lab mem` | mémoire utilisée par pile et au total |
| `./lab container <instance>` | conteneur GLPI de l'instance, pour `docker exec` |
| `./lab backup <instance\|profil>` | sauvegarde base, `/var/glpi` et plugins dans `F:\Dev\glpi-test-lab-data\backups` |
| `./lab seed <profil\|brique>` | recrée ce qui manque dans les briques (comptes d'API, données de démonstration) |
| `./lab connect <instance…>` | connexions « Labo - … » des briques démarrées dans l'Inventaire Docker de l'instance |

`down` et `reset` refusent d'arrêter une instance verrouillée par un agent (`grc-lock.sh`), sauf
avec `--force`. `lab` ne touche qu'aux piles `lab-*` : jamais aux conteneurs de glpi-test-env.

## Contenu du dépôt

| Chemin | Rôle |
|---|---|
| `lab` | commande unique (bash) |
| `instances.txt` | instances GLPI (nom, version, port) |
| `profiles.txt` | profils de `lab up` |
| `stack/` | un fichier de stack par brique (`glpi.yml` : une instance GLPI + sa base) |
| `.env.example` | modèle des réglages locaux (`.env` est généré) |
| `docs/` | architecture, ports, mémoire, compatibilité, procédures |
| `compat/` | modifications proposées aux scripts de glpi-test-env |
| `samples/` | fichiers d'exemple réels des imports des plugins (IaC, SBOM, VEX...), avec leur mode d'import ([samples/README.md](samples/README.md)) |

## Documentation

- [Architecture et choix techniques](docs/architecture.md)
- [Ports](docs/ports.md)
- [Mémoire par profil](docs/memoire.md)
- [Brique Vaultwarden (comptes à privilèges de GRC)](docs/vaultwarden.md)
- [Compatibilité avec glpi-test-env (verrous, déploiement, tests)](docs/compatibilite.md)
- [Briques Docker : Portainer, WUD, Harbor, registre, Forgejo, Traefik](docs/briques.md)
- [Ajouter une brique](docs/ajouter-une-brique.md)
