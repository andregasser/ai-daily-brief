# AI Daily Brief auf dem Ubuntu-Server

Der systemd-Timer startet täglich einen kurzlebigen Container. Für jeden Tageslauf lädt der Container den aktuellen Stand von `main` in ein temporäres Verzeichnis und protokolliert die Commit-ID. Nach dem Lauf löscht er dieses Verzeichnis. Das Entwicklungsprojekt unter `/srv/projects/ai-daily-brief` bleibt für T3 verfügbar. Der Tageslauf braucht dort weder einen Mount noch ein `git pull`.

- In `/srv/docker/ai-daily-brief` liegen `Dockerfile`, `compose.yaml`, `.env` und `entrypoint.sh`.
- In `/srv/data/ai-daily-brief` bleiben der ChatGPT-Login unter `.codex`, der GitHub-Schlüssel unter `.ssh` und die Laufdaten unter `runs`. Im Container ist das Verzeichnis als `/home/developer` eingebunden.

## Themenauswahl mit Feedback steuern

Beim ersten Lauf mit der neuen Vorauswahl legt der Container die Datei
`/srv/data/ai-daily-brief/runs/feedback.json` mit VitalWall als Beispiel
für «weniger davon» an. Die Datei bleibt beim nächsten Start erhalten.
Zum Bearbeiten genügt auf dem Server

```bash
nano /srv/data/ai-daily-brief/runs/feedback.json
```

Trage Beispiele als JSON-Liste ein. Mit `more` wünschst du dir mehr solcher
Beiträge, mit `less` weniger. Am hilfreichsten ist der konkrete Grund.
So kann die Liste beispielsweise aussehen.

```json
[
  {
    "rating": "less",
    "title": "VitalWall und direkte MCP-Aufrufe",
    "reason": "Ein Integrationstipp für Bestandskunden ohne neue Erkenntnis."
  },
  {
    "rating": "more",
    "title": "Lokales Sprachmodell auf einem gewöhnlichen Laptop",
    "reason": "Der Test vergleicht Laufzeit und Speicher auf zwei nachvollziehbaren Aufgaben."
  }
]
```

Bei der nächsten neuen Recherche erhält Codex je die letzten vier Beispiele
pro Bewertung. Titel und Begründung stehen auch im lokalen Auswahlbericht.
Trage keine vertraulichen Informationen ein. Mit `[]` deaktivierst du das
Feedback. Ist die Datei fehlerhaft, läuft die Auswahl ohne Beispiele weiter
und schreibt eine Warnung ins Protokoll. Die Datei bleibt unverändert.

## Bestehenden Server umstellen

Prüfe zuerst den effektiven Startbefehl des Dienstes.

```bash
systemctl show ai-daily-brief.service -p WorkingDirectory -p ExecStart --no-pager
```

Für die Veröffentlichung muss der Dienst `--submit` übergeben. Auch der bisherige Aufruf mit `bash automation/local_daily.sh --submit` funktioniert weiter. Falls der Dienst bisher die Veröffentlichung dem Standardbefehl in Compose überlässt, passe ihn vor dem Wechsel wie unten beschrieben an.

Kopiere die drei Dateien einmalig aus dem aktualisierten Entwicklungsprojekt. Die vorhandene `.env` und das Image bleiben erhalten. Die folgenden Befehle prüfen die neue Konfiguration vor der Aktivierung. Sie erzeugen keine Ausgabe und brauchen kein Codex-Kontingent.

```bash
cd /srv/docker/ai-daily-brief
src=/srv/projects/ai-daily-brief/deploy
cp -p compose.yaml "compose.yaml.bak.$(date +%Y%m%d-%H%M%S)"
cp "$src/Dockerfile" "$src/entrypoint.sh" .
cp "$src/compose.yaml" compose.next.yaml
docker compose -f compose.next.yaml config --quiet &&
  docker compose -f compose.next.yaml run --rm -T ai-daily-brief codex login status &&
  docker compose -f compose.next.yaml run --rm -T ai-daily-brief --test &&
  mv compose.next.yaml compose.yaml
```

Die Tests laufen auf GitHubs aktuellem `main`. Erst nach erfolgreichem Abschluss ersetzt der letzte Befehl die Compose-Datei. Zum Zurückwechseln die gesicherte Compose-Datei wieder als `compose.yaml` ablegen. Das alte Setup braucht dafür wieder das Projektverzeichnis.

## Erstinstallation

Bei einer Neuinstallation mit Docker Compose die drei Dateien und `.env.example` aus `deploy/` in das Docker-Verzeichnis übertragen. Die beiden Verzeichnisse müssen dem Benutzer mit Docker-Zugriff gehören. Unter `/srv/data/ai-daily-brief/.ssh` müssen der eigene GitHub-Deploy-Key `id_ed25519` mit Schreibzugriff auf das Repository und eine geprüfte `known_hosts` für den ED25519-Hostschlüssel von GitHub liegen. Andere Repositories lassen sich über `BRIEF_REMOTE` in `.env` einstellen.

```bash
cd /srv/docker/ai-daily-brief
cp -n .env.example .env
id -u
id -g
nano .env
```

Trage die beiden Zahlen als `USER_UID` und `USER_GID` ein. Baue das Image und melde dich mit ChatGPT an. Bestätige den Gerätecode im Browser.

```bash
docker compose config --quiet
docker compose build
docker compose run --rm ai-daily-brief codex login --device-auth
docker compose run --rm -T ai-daily-brief codex login status
docker compose run --rm -T ai-daily-brief --test
```

Erwartet werden `Logged in using ChatGPT`, eine Commit-ID und bestandene Tests. Bei abgelaufener Sitzung die Anmeldung wiederholen. Zugangsdaten bleiben ausserhalb des Build-Kontexts.

## Tageslauf und Veröffentlichung

Der Dienst nutzt diese Einstellungen für die tägliche Einreichung. Falls beim bestehenden Dienst nur der Startbefehl geändert werden muss, lässt er sich mit `sudo systemctl edit ai-daily-brief.service` überschreiben. Die leere Zeile `ExecStart=` entfernt den alten Befehl im Override.

```ini
[Service]
WorkingDirectory=/srv/docker/ai-daily-brief
ExecStart=
ExecStart=/usr/bin/docker compose run --rm -T ai-daily-brief --submit
```

Der bestehende Timer mit `OnCalendar=*-*-* 07:00:00 Europe/Zurich` kann unverändert bleiben. So prüfst du den nächsten Start und das Protokoll des letzten Laufs.

```bash
systemctl list-timers ai-daily-brief.timer --no-pager
journalctl -u ai-daily-brief.service -n 50 --no-pager
```

Für einen manuellen Lauf im Docker-Verzeichnis den gewünschten Modus angeben, zum Beispiel `docker compose run --rm -T ai-daily-brief --preview`.

| Modus | Ergebnis |
| --- | --- |
| `--test` | Lädt `main` und führt die Python-Tests ohne echte KI-Anfragen aus. |
| `--preview` | Erstellt eine Vorschau im angezeigten Laufverzeichnis. |
| `--local` (Standard) | Aktualisiert nach erfolgreicher Validierung `runs/latest` und übernimmt beim nächsten lokalen Lauf dessen Archiv. |
| `--submit` | Überträgt die validierte Ausgabe auf `brief/YYYY-MM-DD`. GitHub Actions prüft sie vor der Veröffentlichung. |

Die drei redaktionellen Modi verwenden bei einer neuen Generierung Codex-Kontingent. Bereits auf `main` veröffentlichte Tagesausgaben werden übersprungen. Bei `--submit` verhindert auch ein bestehender Tagesbranch eine erneute Einreichung. Alte Laufverzeichnisse bleiben für die Diagnose erhalten. Beim Aufräumen das Ziel von `runs/latest` aufbewahren.

Änderungen an Generator, Textvorgaben und Quellen kommen mit dem nächsten Lauf von `main`. Änderungen an den Dateien in `deploy/` müssen separat ins Docker-Verzeichnis übernommen werden. Bei geänderten Python-Abhängigkeiten die Versionen im Dockerfile mit `automation/requirements.txt` abgleichen und das Image neu bauen.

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
