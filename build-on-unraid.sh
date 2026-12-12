#!/bin/bash
# Auf dem Unraid-Server im Terminal ausführen, im Ordner mit diesem Skript:
#   cd /mnt/user/appdata/datacollector-src && bash build-on-unraid.sh
set -e
cd "$(dirname "$0")"
docker build -t ghcr.io/badfrog18/datacollector:latest .
# Unraid-Vorlage installieren, damit der Container unter "Docker > Container hinzufügen" auswählbar ist
mkdir -p /boot/config/plugins/dockerMan/templates-user
cp unraid/datacollector.xml /boot/config/plugins/dockerMan/templates-user/my-Datencollector.xml
echo "Fertig. Jetzt in Unraid: Docker > Container hinzufügen > Vorlage 'Datencollector' wählen."
echo "Nach Code-Updates: Skript erneut ausführen, dann den Container in Unraid neu starten (Force Update)."
