# Workprint für Home Assistant

[![CI](https://github.com/LufakoHA/ha-bestelltool/actions/workflows/ci.yml/badge.svg)](https://github.com/LufakoHA/ha-bestelltool/actions/workflows/ci.yml)

Diese HACS-Custom-Component verbindet Home Assistant mit einem **Workprint-Server**.
Workprint ist ein separates, selbst gehostetes Projekt zur Verwaltung von
3D-Druck-Aufträgen. Dieses Repository enthält **nur die Home-Assistant-Integration**,
nicht den Server.

> **Wichtig:** Die Integration funktioniert ausschließlich zusammen mit einem
> laufenden Workprint-Server. Ohne Server können weder die Einrichtung noch die
> Sensoren oder Aktionen verwendet werden. Server-URL und API-Token werden im
> Config Flow in Home Assistant eingegeben und sind nicht im Repository hinterlegt.

> **Name und Domain:** Das Projekt heißt seit Version 1.7.0 **Workprint**. Die Domain der
> Integration bleibt `bestelltool`, damit bestehende Installationen, Entity-IDs und
> Aktionen (`bestelltool.approve_order` …) weiter funktionieren.

## Funktionen

- Einrichtung über die Home-Assistant-Oberfläche (URL und API-Token)
- Aktualisierung per `DataUpdateCoordinator` alle 60 Sekunden
- Push-Aktualisierung über einen signierten Webhook des Workprint-Servers
- Sensoren für offene Aufträge, wartende Freigaben, offenen Betrag, nächsten
  Wunschtermin, aktuellen Druck und Filament-Warnungen
- Aktionen zum Freigeben, Ablehnen, Weiterschalten, Stornieren, Bezahlen und
  Sortieren der Warteschlange
- Button zum Starten des nächsten Drucks
- Optionen zum nachträglichen Ändern von URL und Token

## Installation über HACS

1. HACS in Home Assistant öffnen.
2. **Integrationen** auswählen und über das Drei-Punkte-Menü
   **Benutzerdefinierte Repositories** öffnen.
3. `https://github.com/LufakoHA/ha-bestelltool` als Repository hinzufügen und
   als Kategorie **Integration** wählen.
4. Die Integration **Workprint** installieren.
5. Home Assistant neu starten.

Alternativ kann der Ordner `custom_components/bestelltool` manuell nach
`config/custom_components/bestelltool` kopiert werden.

## Einrichtung

Voraussetzung ist ein erreichbarer Workprint-Server und ein API-Token mit
Lesezugriff auf Status, Aufträge, Positionen, Zahlungen und Warteschlange sowie
Schreibzugriff für die gewünschten Aktionen.

1. In Home Assistant **Einstellungen → Geräte & Dienste → Integration hinzufügen**
   öffnen.
2. **Workprint** suchen und auswählen.
3. Die **Basis-URL des Servers ohne `/api/v1`** eintragen, zum Beispiel
   `http://bestelltool.local:3003`. Ein abschließender Schrägstrich wird entfernt;
   `/api/v1` hängt die Integration intern an.
4. Den API-Token eintragen und bestätigen.

Die Verbindung wird mit `GET /api/v1/ha/status` und
`Authorization: Bearer <token>` geprüft. Bei Erfolg wird ein Gerät **Workprint**
mit allen Sensoren und dem Button angelegt.

URL und Token können später über **Konfigurieren** an der Integration geändert
werden. Die Integration wird danach neu geladen.

## Sensoren

Die Entitätsnamen sind deutsch. Die tatsächlichen Entity-IDs hängt Home Assistant
aus Geräte- und Entitätsnamen; bei deutscher Oberfläche entstehen beispielsweise:

| Entität | Bedeutung |
| --- | --- |
| `sensor.workprint_offene_auftrage` | Anzahl offener Aufträge |
| `sensor.workprint_wartende_freigaben` | Anzahl wartender Freigaben |
| `sensor.workprint_offener_betrag` | Offener Betrag in EUR |
| `sensor.workprint_nachster_wunschtermin` | Nächster Wunschtermin (Datum) |
| `sensor.workprint_aktueller_druck` | Titel des aktuellen Drucks |
| `sensor.workprint_filament_warnungen` | Anzahl der Filament-Warnungen |
| `sensor.workprint_knappe_filamente` | Anzahl knapper Filamente |
| `button.workprint_nachsten_druck_starten` | Startet den nächsten Druck |

Der Sensor **Aktueller Druck** hat die Attribute `position_id`, `order_id`,
`order_number`, `title`, `customer_name` und `started_at`. Der Sensor
**Filament-Warnungen** enthält die vollständige Warnliste im Attribut `warnings`.

## Aktionen

Alle Aktionen sind unter **Entwicklerwerkzeuge → Aktionen** verfügbar. Die
Workprint-API verwendet als Auftragsart weiterhin den Wert `commercial`; in der
Oberfläche wird dieser Wert als **Standard** angezeigt. Bei der Aktion
`advance_order_status` wird `standard` automatisch nach `commercial` übersetzt.

| Aktion | Felder | Wirkung |
| --- | --- | --- |
| `bestelltool.approve_order` | `order_id`, `order_type`, `payment_mode` | Gibt einen Auftrag frei. `order_type`: `friends_family` oder **Standard** (API-Wert `commercial`). `payment_mode`: `after_print` oder `prepay`. |
| `bestelltool.reject_order` | `order_id`, `reason` | Lehnt einen Auftrag mit Begründung ab. |
| `bestelltool.advance_order_status` | `order_id`, optional `order_type`, `payment_mode`, `note` | Schaltet den Auftrag über `POST /api/v1/orders/{id}/advance` weiter. Die optionalen Felder werden als `null` gesendet, wenn sie leer bleiben. |
| `bestelltool.advance_position_status` | `position_id`, optional `force`, `note`, `grams_actual`, `minutes_actual` | Schaltet die Position über `POST /api/v1/positions/{id}/advance` weiter. Es gibt bewusst **keinen** frei wählbaren Statusparameter. |
| `bestelltool.cancel_order` | `order_id`, optional `reason` | **Destruktiv:** storniert den Auftrag endgültig über `POST /api/v1/orders/{id}/cancel`. |
| `bestelltool.mark_paid` | `order_id`, optional `amount_cents`, `method` | Erfasst eine Zahlung. Ohne Betrag werden Auftrag und Kostenabrechnung geladen und der verbleibende Kundengesamtbetrag bezahlt. |
| `bestelltool.reorder_queue` | `position_ids` | Legt die Reihenfolge der Warteschlange über `PUT /api/v1/queue` fest. |
| `bestelltool.print_started` | optional `position_id`, `note` | Meldet einen Druckstart an `POST /api/v1/ha/print-started`. |
| `bestelltool.print_ended` | optional `position_id`, `success`, `grams_actual`, `minutes_actual`, `note` | Meldet ein Druckende an `POST /api/v1/ha/print-ended`. |

Beispiel für eine Freigabe:

```yaml
action: bestelltool.approve_order
data:
  order_id: 42
  order_type: standard
  payment_mode: after_print
```

Beispiel für das Weiterschalten einer Position:

```yaml
action: bestelltool.advance_position_status
data:
  position_id: 12
  force: false
  note: "Druck manuell gestartet"
```

## Button

Der Button **Nächsten Druck starten** ruft `POST /api/v1/queue/next` auf und
aktualisiert anschließend die Sensoren. Er kann direkt auf einem Dashboard
verwendet oder per Automation gedrückt werden:

```yaml
action: button.press
target:
  entity_id: button.workprint_nachsten_druck_starten
```

## Webhook

Beim Einrichten registriert die Integration einen Home-Assistant-Webhook mit
einem zufällig erzeugten Secret. Die von Home Assistant erzeugte URL wird per
`PUT /api/v1/ha/webhook` an den Workprint-Server übermittelt:

```json
{
  "url": "https://home-assistant.example/api/webhook/...",
  "secret": "...",
  "enabled": true
}
```

Der Server signiert jeden Webhook-Aufruf mit
`X-Workprint-Signature: sha256=<hex HMAC-SHA256 des unveränderten Bodys>`. Aus Kompatibilität
sendet er zusätzlich `X-Bestelltool-Signature`; die Integration akzeptiert beide Namen.
Die Integration berechnet denselben HMAC mit dem Secret und vergleicht ihn
konstantzeitig. Nur bei gültiger Signatur wird eine Aktualisierung des
Coordinators angefordert; ungültige Anfragen werden mit HTTP 401 abgelehnt.
Der optionale Header `X-Workprint-Event` (zusätzlich `X-Bestelltool-Event`) wird nur für Debug-Logs verwendet.

Beim Entladen der Integration wird der Webhook abgemeldet und mit
`{"url": null, "secret": null, "enabled": false}` deaktiviert.

Damit Push-Updates ankommen, muss der Workprint-Server die von Home Assistant
erzeugte Webhook-URL erreichen können. Ist Home Assistant nur im lokalen Netz
erreichbar, funktioniert die Integration weiterhin per 60-Sekunden-Polling.
Für externe Server muss die Home-Assistant-URL (inklusive HTTPS) erreichbar sein;
die URL stammt aus der Home-Assistant-Konfiguration für interne/externe URLs.

## Beispielautomationen

Die folgenden Automationen sind Beispiele. Sensornamen der Bambu-Lab-Integration
müssen an die eigene Installation angepasst werden. Der aktuelle Workprint-Druck
liefert die `position_id` als Attribut.

### Druckstart melden

```yaml
alias: "Bambu Lab: Druckstart an Workprint melden"
description: "Meldet den Start eines Bambu-Lab-Drucks an den Workprint-Server."
triggers:
  - trigger: state
    entity_id: sensor.bambu_lab_x1c_current_stage
    to: "printing"
actions:
  - action: bestelltool.print_started
    data:
      position_id: >-
        {{ state_attr('sensor.workprint_aktueller_druck', 'position_id') }}
      note: "Bambu Lab gestartet"
mode: single
```

### Druckende melden

```yaml
alias: "Bambu Lab: Druckende an Workprint melden"
description: "Meldet das Ende eines Bambu-Lab-Drucks an den Workprint-Server."
triggers:
  - trigger: state
    entity_id: sensor.bambu_lab_x1c_current_stage
    from: "printing"
    to: "finish"
actions:
  - action: bestelltool.print_ended
    data:
      position_id: >-
        {{ state_attr('sensor.workprint_aktueller_druck', 'position_id') }}
      success: true
      grams_actual: >-
        {{ states('sensor.bambu_lab_x1c_total_weight') | float(0) }}
      minutes_actual: >-
        {{ (states('sensor.bambu_lab_x1c_print_duration') | int(0) / 60) | round(0) }}
      note: "Bambu Lab beendet"
mode: single
```

Bei einem fehlgeschlagenen Druck kann derselbe Aufruf mit `success: false` und
einer Notiz verwendet werden.

### Benachrichtigung bei wartenden Freigaben

```yaml
alias: "Workprint: Wartende Freigaben melden"
triggers:
  - trigger: numeric_state
    entity_id: sensor.workprint_wartende_freigaben
    above: 0
actions:
  - action: notify.persistent_notification
    data:
      title: "Workprint"
      message: >-
        Es warten {{ states('sensor.workprint_wartende_freigaben') }}
        Freigaben auf Bearbeitung.
mode: single
```

## Fehlerbehebung

**`cannot_connect` bei der Einrichtung**
- Die Basis-URL muss mit `http://` oder `https://` beginnen und **ohne** `/api/v1`
  eingegeben werden.
- Prüfen, ob der Workprint-Server vom Home-Assistant-Host erreichbar ist und
  Port sowie Firewall stimmen.
- Der Status-Endpunkt muss `GET /api/v1/ha/status` beantworten.

**`invalid_auth`**
- Der API-Token ist falsch, abgelaufen oder hat nicht die benötigten Rechte.
- Einen neuen Token in Workprint erzeugen und unter **Konfigurieren** eintragen.

**Webhook löst keine Aktualisierung aus**
- Der Workprint-Server muss die von Home Assistant erzeugte URL erreichen.
- Bei einer internen Home-Assistant-URL ist Push aus dem Internet nicht möglich;
  die Sensoren aktualisieren sich weiterhin jede Minute.
- Nach Änderungen an der externen URL die Integration neu laden, damit der
  Webhook erneut registriert wird.
- Im Home-Assistant-Log nach `Workprint webhook` suchen. Ungültige Signaturen
  werden mit einer Warnung und HTTP 401 abgelehnt.

**Aktion meldet „No outstanding amount to pay“**
- Der Auftrag ist bereits vollständig bezahlt. Statt `mark_paid` ohne Betrag kann
  ein expliziter Betrag übergeben werden, sofern eine Teilzahlung gewünscht ist.

**Entity-IDs weichen ab**
- Home Assistant leitet Entity-IDs aus der Sprache und den Namen ab. Bei einer
  englischen Oberfläche heißen die Sensoren entsprechend englisch; die
  Übersetzungen liegen in `translations/en.json`.

## Entwicklung

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements_test.txt
.venv/Scripts/pytest
.venv/Scripts/ruff check .
.venv/Scripts/ruff format --check .
```

Die Tests verwenden `pytest-homeassistant-custom-component`. Die CI führt
HACS-Validierung, `hassfest` und die Pytest-Suite aus.

Für die HACS-Validierung müssen im öffentlichen GitHub-Repository zusätzlich
eine Beschreibung, die Themen `home-assistant`, `hacs` und `bestelltool` sowie
aktivierte Issues hinterlegt sein. Diese Metadaten lassen sich nicht über die
Dateien im Repository setzen.

## Lizenz

MIT, siehe [LICENSE](LICENSE).
