# Fahrrad Koch GmbH · Kunden-, Bestell- und Artikelverwaltung

Eine deutschsprachige Desktopanwendung für den Fahrradhandel. Sie verwaltet Kunden, Artikel und Bestellungen in einer lokalen SQLite-Datei.

## Start

Python 3.10 oder neuer und ein beschreibbarer Projektordner werden benötigt. Die Oberfläche verwendet PyQt6. Im Projektordner die Abhängigkeiten installieren:

```sh
python3 -m pip install -r requirements.txt
```

Den Projektordner herunterladen und entpacken. Im Terminal in diesen Ordner wechseln und starten:

```sh
python3 main.py
```

Unter Windows funktioniert auch `py main.py`. Beim ersten Start erzeugt die Anwendung neben dem Quellcode die Datei `fahrrad_koch.db`. Sie enthält zwei fiktive Kunden, drei Artikel und eine Beispielbestellung. Spätere Starts öffnen dieselbe Datenbank.

## Bedienung

- In jedem Register lassen sich Datensätze anlegen, suchen, ansehen, ändern und nach Bestätigung löschen. Das Suchfeld filtert die Liste beim Tippen. Zum Bearbeiten eine Zeile doppelt anklicken.
- Für eine Bestellung zuerst den Kunden wählen. Artikel und Menge auswählen und mit **Artikel hinzufügen / Menge setzen** übernehmen. Dies für weitere Artikel wiederholen. Die Tabelle zeigt Stückpreise, Positionssummen und darunter den Gesamtpreis.
- Zum Ändern einer Menge die Position anklicken, die neue Menge eingeben und übernehmen. **Position entfernen** löscht die markierte Zeile aus dem Entwurf. **Speichern** bucht alle Änderungen gemeinsam.
- Bestellungen lassen sich über Nummer, Datum oder Kundenname finden. Beim Speichern wird der verfügbare Bestand angepasst, beim Löschen werden die Mengen zurückgebucht. Kunden und Artikel mit bestehenden Bestellungen sind vor dem Löschen geschützt.
- Zum Ausprobieren die Bestellung von Lina Sommer öffnen. Ein Fahrradkorb und zwei Klingeln ergeben 42,75 €. Die Menge der Klingel auf drei setzen und übernehmen. Der Gesamtpreis steigt auf 51,65 €. **Abbrechen** verwirft den Versuch.

## Aufbau und Unterrichtskonzepte

| Datei | Aufgabe und Beispiel |
| --- | --- |
| `main.py` | PyQt6 für Fenster, Formulare und Tabellen. Ein Objekt der Klasse `Page` verwaltet jeweils ein Register. Sein Attribut `table` bestimmt die Datenquelle, die Methode `refresh` aktualisiert die Liste. |
| `database.py` | SQLite-Zugriff und Eingabeprüfung. Die Funktion `money(cents)` wandelt eine ganze Centzahl in einen formatierten Text um. `save_order` durchläuft die Positionen in einer Schleife und prüft mit einer Verzweigung den Bestand. |
| `schema.sql` | Tabellen, Primärschlüssel, Fremdschlüssel und fiktive Startdaten. Ein Kunde kann mehrere Bestellungen haben. Jede Position verbindet eine Bestellung mit einem Artikel und speichert Menge und damaligen Einzelpreis. |
| `test_database.py` | Automatisierte Tests mit temporären Datenbanken. Ausführen mit `python3 -m unittest -v`. |

Im Bestellfenster bildet ein Dictionary jede Artikelnummer auf ein Tupel aus Menge und Preis ab. Die Kundenliste liefert die Einträge für das Auswahlfeld. Eingaben werden als Text gelesen und für Berechnungen in ganze Zahlen umgewandelt. Geldbeträge werden in Cent gespeichert. SQL-Platzhalter binden Nutzereingaben. Eine SQLite-Transaktion fasst die Bestellung und die Bestandsbuchungen zusammen.

## KI-Unterstützung

OpenAI Codex wurde für den Entwurf, die Implementierung, die Dokumentation und die Erstellung und Ausführung der Tests eingesetzt.
