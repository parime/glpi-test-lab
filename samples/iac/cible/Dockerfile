# Cible d'analyse fictive : volontairement mal configurée pour produire des constats.
FROM debian:latest
RUN apt-get update && apt-get install -y curl
ADD https://downloads.example/outil.tar.gz /opt/
EXPOSE 22
CMD ["/opt/outil"]
