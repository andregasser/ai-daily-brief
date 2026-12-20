# AI Daily Brief auf dem Ubuntu-Server

Der Container führt eine Ausgabe aus und beendet sich. Die Uhrzeit bestimmt der Host. Es gibt keinen Webdienst, keinen Port und keinen automatischen Push. Der T3-Container und sein Login bleiben getrennt.

## 1. Dateien bereitstellen

Das Projekt unter `/srv/projects/ai-daily-brief` muss den neuen Codex-Generator und `automation/local_daily.sh` enthalten. Benutze für alle Befehle das Konto mit Docker-Zugriff. Die Zielverzeichnisse müssen diesem Benutzer gehören.

```bash
cd /srv/projects/ai-daily-brief
mkdir -p /srv/docker/ai-daily-brief
mkdir -p -m 700 /srv/data/ai-daily-brief
cp deploy/Dockerfile deploy/compose.yaml /srv/docker/ai-daily-brief/
cp -n deploy/.env.example /srv/docker/ai-daily-brief/.env
cd /srv/docker/ai-daily-brief
id -u
id -g
nano .env
```

Trage die beiden Zahlen als USER_UID und USER_GID ein. Die Datei enthält keine Zugangsdaten. Der Build installiert Codex und die Python-Umgebung in /opt/tools. Bei Änderungen an automation/requirements.txt die Paketversion im Dockerfile abgleichen und neu bauen.

## 2. Bauen und ohne Generierung prüfen

```bash
docker compose config
docker compose build
docker compose run --rm ai-daily-brief codex --version
docker compose run --rm ai-daily-brief python3 -m unittest discover -s tests
```

Die Befehle nach dem Dienstnamen ersetzen jeweils den Standardbefehl des Containers. Die Tests verwenden keine echte KI-Anfrage.

## 3. Einmal mit ChatGPT anmelden

```bash
docker compose run --rm ai-daily-brief codex login --device-auth
docker compose run --rm ai-daily-brief codex login status
```

Bestätige den Gerätecode im Browser. Erwartete Meldung ist `Logged in using ChatGPT`. Der Login bleibt in `/srv/data/ai-daily-brief/.codex`. Behandle dieses Verzeichnis vertraulich. Bei abgelaufener Sitzung die Anmeldung wiederholen.

## 4. Ausgabe manuell erzeugen

```bash
docker compose run --rm ai-daily-brief
cat /srv/data/ai-daily-brief/runs/latest/data/latest.json
```

Der Standardbefehl startet `bash automation/local_daily.sh --local` und verwendet Codex-Kontingent. Die Eingabedateien werden aus dem schreibgeschützten Projekt kopiert. Nach erfolgreicher Validierung zeigt `runs/latest` auf die fertige Website. Die nächste Ausgabe übernimmt deren Archiv. Pro Tag wird nur eine erfolgreiche lokale Ausgabe erzeugt. Bei Fehlern bleibt der letzte erfolgreiche Stand erhalten. Alte Laufverzeichnisse werden nicht automatisch gelöscht. Bewahre das Ziel von `runs/latest` auf.

## 5. Optional täglich starten

Prüfe mit `timedatectl` die Zeitzone des Hosts. Für einen Ubuntu-Host mit Europe/Zurich folgende Zeile über `crontab -e` beim selben Benutzer eintragen. Der Container setzt die Host-Zeitzone nicht. Bei ausgeschaltetem Server entfällt der Termin.

```cron
0 7 * * * cd /srv/docker/ai-daily-brief && /usr/bin/docker compose run --rm -T ai-daily-brief >> /srv/data/ai-daily-brief/daily.log 2>&1
```

Die Logdatei auf dem Host bleibt nach dem Entfernen des Containers bestehen. Sie muss bei Bedarf separat rotiert werden. Zum Abschalten die Cronzeile entfernen. Der bisherige API-Zeitplan auf GitHub bleibt aktiv, bis er dort deaktiviert oder ersetzt wird.

## Tokenverbrauch prüfen

Nach jeder Codex-Phase zeigt die Konsole Laufzeit, Eingabe, Cache, Ausgabe, Reasoning und abgeschlossene Websuchaktionen. Am Ende der Generierung folgt die Summe des aktuellen Versuchs. Das Monitoring benötigt keinen zusätzlichen Modellaufruf.

Die Tagesdatei enthält unter `runs` alle gemessenen Versuche einschließlich Vorschauen und Fehlversuchen. Der Schlüssel entspricht dem Namen des jeweiligen Laufverzeichnisses. `totals` auf oberster Ebene summiert die gemeldeten Werte des Tages. Bei einer Wiederaufnahme zählen nur neu ausgeführte Phasen.

```bash
cat "/srv/data/ai-daily-brief/runs/metrics/$(TZ=Europe/Zurich date +%F).json"
```

Im einzelnen Lauf liegt eine Kopie unter `.ai-daily/diagnostics/token-usage.json`. Der Generierungsstatus sagt nichts über das spätere Rendering oder die Veröffentlichung aus. Cache-Tokens sind in der Eingabe und Reasoning-Tokens in der Ausgabe enthalten. Die Summe ist Eingabe plus Ausgabe. Bei fehlenden Angaben steht `null` bzw. `?`. Bei `complete: false` sind die gemeldeten Summen unvollständig. Das ist keine Abrechnung des ChatGPT-Kontingents. Laufende und frühere Versuche ohne Monitoring werden nicht nachträglich erfasst.

Unter `stages` stehen je Aufruf die Anzahl der übergebenen Quellenauszüge (`evidence_pages`) und die Zeichenanzahl ihrer Texte (`evidence_chars`). Die Konsole zeigt für Entwurf und Review zusätzlich die Werte vor der Auswahl. Die Zeichenanzahl umfasst nur die Auszüge, keine weiteren Anweisungen oder Websuchergebnisse.

## Tagescache für Quellenauszüge

Der Starter speichert erfolgreich geladene Artikelauszüge in `/srv/data/ai-daily-brief/runs/evidence.sqlite3`. Vorschau und reguläre Läufe teilen sich den Cache. Beim ersten Zugriff nach Mitternacht in der konfigurierten Zeitzone werden ältere Auszüge entfernt. Änderungen am selben Artikel können deshalb bis zum nächsten Tag fehlen. Die RSS-Feeds werden weiterhin bei jeder neuen Vorbereitung abgefragt.

Die Konsole meldet pro Abrufgruppe die Anzahl neuer Abrufe, wiederverwendeter Auszüge und vorübergehend ausgesetzter Abrufe. HTTP 403 pausiert die URL für 30 Minuten, HTTP 429 die Domain. Bereits laufende Anfragen werden nicht abgebrochen. Bei zwei Fehlern oder einem HTTP 429 innerhalb von sechs Stunden erhält die Domain niedrigere Priorität. Codex erhält diese Hinweise unter `recent_fetch_problems`. Fehler und pausierte Abrufe zählen nie als Beleg.
