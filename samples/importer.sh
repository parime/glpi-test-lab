#!/usr/bin/env bash
# Importe tous les fichiers d'exemple de samples/ dans une instance GLPI de test, par le code
# d'import des plugins (samples/importer.php, lancé dans le conteneur), et affiche un bilan ;
# ou supprime tout ce qu'un import précédent a créé.
#
# Usage : samples/importer.sh [importer|nettoyer] [conteneur]
#   action    : importer (défaut) ou nettoyer
#   conteneur : conteneur Docker de l'instance GLPI ; défaut : $G12 (posé par
#               « eval "$(sh grc-lock.sh take-any)" » de glpi-test-env)
#
# Seulement sur une instance DE TEST : tout est créé dans l'entité « Labo : fichiers d'exemple ».
# Code de sortie : 0 sans échec, 1 si un import a échoué, 2 en cas d'erreur d'usage.
set -euo pipefail

action=${1:-importer}
conteneur=${2:-${G12:-}}
case "$action" in
  importer | nettoyer) ;;
  *)
    echo "Usage : $0 [importer|nettoyer] [conteneur]" >&2
    exit 2
    ;;
esac
if [ -z "$conteneur" ]; then
  echo "Conteneur GLPI non précisé (argument ou variable G12)." >&2
  exit 2
fi
if [ "$(docker inspect -f '{{.State.Running}}' "$conteneur" 2>/dev/null)" != true ]; then
  echo "Le conteneur « $conteneur » ne tourne pas." >&2
  exit 2
fi

here=$(cd "$(dirname "$0")" && pwd)
# Sous Git Bash (Windows), Docker attend un chemin Windows et aucune conversion automatique.
if command -v cygpath >/dev/null 2>&1; then
  here=$(cygpath -m "$here")
  export MSYS_NO_PATHCONV=1
fi

cible=/tmp/labo-samples
nettoyer_conteneur() {
  docker exec -u 0 "$conteneur" rm -rf "$cible" || true
}
trap nettoyer_conteneur EXIT

nettoyer_conteneur
docker cp "$here" "$conteneur:$cible"
docker exec -u 0 "$conteneur" chmod -R a+rX "$cible"

# Utilisateur du serveur web de l'image (www-data pour les images officielles de GLPI).
utilisateur=$(docker exec "$conteneur" sh -c 'stat -c %U /var/glpi/files 2>/dev/null || stat -c %U /var/www/glpi/files 2>/dev/null || echo www-data')
echo "Instance : $conteneur, action : $action"
docker exec -u "$utilisateur" "$conteneur" php "$cible/importer.php" "$action" "$cible"
