# GOLD-AID-Aufgaben unter Windows: Schritt für Schritt

Diese Anleitung ist für alle, die noch nie mit Python oder PsychoPy gearbeitet haben.
Gehen Sie die Schritte der Reihe nach durch. Sie brauchen keine Programmierkenntnisse.

Die Aufgaben sind **CPT**, **Sternberg**, **Gap/Overlap** und **Antisakkaden**. Sie werden in einem
Einstellungsfenster ausgewählt und gestartet.

**Datenschutz:** Geben Sie als Teilnehmer-ID nie einen echten Namen ein. Nehmen Sie nur einen
Code wie `test01`.

---

## Was Sie brauchen

- Einen PC mit **Windows 10 oder 11** (64 Bit).
- Ein Benutzerkonto, das Programme installieren darf (Administratorrechte). Fragen Sie im
  Zweifel Ihre IT.
- Etwa 3 GB freien Speicherplatz und eine Internetverbindung.
- Ein kostenloses **GitHub-Konto** (https://github.com). Schicken Sie uns Ihren GitHub-Namen,
  dann laden wir Sie zum Projekt ein.

---

## Schritt 1: Die Einladung annehmen

1. Sie bekommen von GitHub eine E-Mail mit dem Betreff „… invited you to collaborate“.
2. Klicken Sie in der E-Mail auf **„View invitation“** und dann auf **„Accept invitation“**.
3. Danach sehen Sie die Projektseite **psychopy-gold-aid-tasks**. Lassen Sie sie offen.

## Schritt 2: Die Aufgaben herunterladen

1. Klicken Sie auf der Projektseite auf den grünen Knopf **„Code“**.
2. Klicken Sie im aufklappenden Menü ganz unten auf **„Download ZIP“**.
3. Öffnen Sie den **Explorer** (gelbes Ordner-Symbol in der Taskleiste) und dort links
   **Downloads**.
4. **Wichtig:** Klicken Sie mit der **rechten** Maustaste auf `psychopy-gold-aid-tasks-main.zip`
   und wählen Sie **„Alle extrahieren …“** → **„Extrahieren“**. Ein einfacher Doppelklick
   reicht nicht: Dann schaut Windows nur in die ZIP-Datei hinein, und die Aufgaben laufen von
   dort aus nicht.
5. Es entsteht ein Ordner `psychopy-gold-aid-tasks-main`. Verschieben Sie ihn in Ihren Ordner
   **Dokumente**. Dort bleibt er.

## Schritt 3: PsychoPy installieren

PsychoPy ist das Programm, das die Aufgaben auf dem Bildschirm zeigt.

1. Öffnen Sie https://www.psychopy.org/download.html.
2. Laden Sie bei **„PsychoPy Standalone“** die Version für **Windows** herunter. Das ist eine
   Datei, die auf `.exe` endet. Nehmen Sie **nicht** „PsychoPy Studio (Beta)“.
3. Doppelklicken Sie auf die heruntergeladene `.exe`-Datei.
4. Zeigt Windows ein blaues Fenster „Der Computer wurde durch Windows geschützt“? Dann klicken
   Sie auf **„Weitere Informationen“** und danach auf **„Trotzdem ausführen“**.
5. Fragt Windows, ob die App Änderungen vornehmen darf, klicken Sie auf **„Ja“**.
6. Klicken Sie im Installationsprogramm immer auf **„Weiter“** bzw. **„Next“** und am Ende auf
   **„Fertig stellen“** bzw. **„Finish“**. Die vorgeschlagenen Einstellungen passen.

## Schritt 4: PsychoPy zum ersten Mal öffnen

1. Öffnen Sie das **Startmenü** (Windows-Taste), tippen Sie `PsychoPy` und klicken Sie auf das
   Programm.
2. Der erste Start dauert lange, manchmal mehrere Minuten. Bitte warten Sie.
3. Fragt PsychoPy nach Updates oder zeigt einen Begrüßungs-Tipp, schließen Sie das Fenster.
4. PsychoPy öffnet mehrere Fenster (Builder, Coder, Runner). Sie brauchen nur den **Coder**.
   Ist er nicht zu sehen: oben im Menü **„Ansicht“** (View) → **„Coder“** wählen.

## Schritt 5: Die LSL-Erweiterung installieren (einmalig)

Die Aufgaben senden ihre Zeitmarken über „LSL“ an die Aufzeichnung. Dafür braucht PsychoPy eine
kleine Erweiterung namens **pylsl**.

1. Im Coder oben im Menü: **„Werkzeuge“** (Tools) → **„Plugin/Paket-Manager …“**
   (Plugin/packages manager).
2. Wählen Sie den Reiter **„Pakete“** (Packages).
3. Tippen Sie in das Suchfeld `pylsl` und klicken Sie auf **„Installieren“** (Install).
4. Warten Sie, bis die Installation fertig ist, und schließen Sie den Manager.

Sieht das Menü bei Ihnen anders aus, überspringen Sie diesen Schritt und machen Sie mit Schritt 6
weiter. Den ersten Durchgang machen Sie ohnehin als **Testlauf ohne LSL**, und dafür braucht es
pylsl nicht. Schicken Sie uns dann ein Bildschirmfoto vom Menü „Werkzeuge“.

## Schritt 6: Das Einstellungsfenster öffnen

1. Im Coder oben im Menü: **„Datei“** (File) → **„Öffnen …“** (Open).
2. Gehen Sie zu **Dokumente** → `psychopy-gold-aid-tasks-main` und öffnen Sie die Datei
   **`run_gold_aid.py`**. Ihr Programmtext erscheint. Bitte nichts daran ändern.
3. Klicken Sie oben in der Werkzeugleiste auf den **grünen Start-Knopf** (Dreieck, „Run“).
   Wechselt PsychoPy dabei in das Fenster **Runner**, ist das in Ordnung.
4. Das Fenster **„GOLD-AID – Aufgaben“** erscheint.

## Schritt 7: Eine Aufgabe einstellen und starten

Gehen Sie das Fenster von oben nach unten durch:

1. **Aufgabe:** Wählen Sie in der Liste die Aufgabe. Darunter steht eine kurze Beschreibung.
   Rechts tragen Sie bei **Teilnehmer-ID** einen Code ein, z. B. `test01`.
2. **Parameter:** Hier stehen die Einstellungen der Aufgabe, zum Beispiel Zeiten und
   Durchgänge. Fahren Sie mit der Maus über eine Bezeichnung, dann erscheint eine Erklärung.
   Für einen ersten Versuch lassen Sie alles, wie es ist.
3. **Stimulusbilder:** Hier legen Sie fest, welche Bilder gezeigt werden. Beim CPT sind das
   zwei Ordner, **Tiere** und **Pflanzen**, bei Sternberg die Ordner für Test und Übung.
   Beispielbilder sind schon eingetragen. Leer bedeutet: eine einfache Form. Felder mit `*`
   müssen ausgefüllt sein.
4. **Bildschirm:** Welcher Monitor die Aufgabe zeigt. Bei einem einzigen Monitor bleibt es bei
   `0`. Mit **„Neu erkennen“** sucht PsychoPy die angeschlossenen Monitore. **„Vollbild“** sollte
   angehakt sein.
5. Für den ersten Durchgang haken Sie unten **„Testlauf ohne LSL“** an.
6. Klicken Sie auf **„Starten“**. Das Aufgabenfenster öffnet sich. Folgen Sie den Anweisungen
   auf dem Bildschirm.
7. Mit **Esc** (oben links auf der Tastatur) brechen Sie eine Aufgabe jederzeit ab.

Mit **„Speichern …“** sichern Sie eine Einstellung als Datei, mit **„Laden …“** holen Sie sie
wieder. Beim nächsten Öffnen zeigt das Fenster automatisch die zuletzt gestartete Einstellung.

## Schritt 8: Mit der echten Aufzeichnung (LSL)

Wenn der Testlauf funktioniert hat und die Aufzeichnung (z. B. LabRecorder) läuft:

1. Nehmen Sie den Haken bei **„Testlauf ohne LSL“** heraus.
2. Klicken Sie auf **„Starten“**.
3. Beim ersten Mal fragt die **Windows-Firewall** vielleicht, ob Python im Netzwerk kommunizieren
   darf. Klicken Sie auf **„Zugriff zulassen“**. Ohne diese Erlaubnis kommen die Zeitmarken nicht
   an.

Name und Inhalt der Zeitmarken stellen Sie unter **„Marker (LSL / TTL) …“** ein. Was Sie dort nicht
kennen, lassen Sie bitte unverändert.

**TTL-Pulse für BIOPAC** (ebenfalls unter **„Marker (LSL / TTL) …“**) richten wir mit Ihnen
gemeinsam ein. Sie brauchen ein passendes Kabel oder Modul, und vor der ersten Sitzung muss man
mit **„Testpuls (255)“** in AcqKnowledge nachsehen, ob die Pulse ankommen. Solange das nicht
geklärt ist, bleibt **Ausgang** auf `off`.

## Wo die Ergebnisse landen

Im Ordner `psychopy-gold-aid-tasks-main` → **`data`**. Für jeden Durchgang gibt es:

- eine Datei `<Aufgabe>_<ID>_<Datum>_<Uhrzeit>.csv`, eine Zeile pro Durchgang (in Excel zu öffnen),
- eine Datei `…_events.csv` mit allen gesendeten Zeitmarken,
- die verwendete Einstellung.

## Eine neue Version installieren

Wenn wir Ihnen sagen, dass es eine neue Version gibt:

1. Laden Sie wie in **Schritt 2** die ZIP-Datei neu herunter und entpacken Sie sie mit
   **„Alle extrahieren …“**.
2. Kopieren Sie aus dem alten Ordner in den neuen:
   - den Ordner **`data`** (Ihre Ergebnisse!),
   - die Datei `gold_aid_last.json` (Ihre letzte Einstellung), falls vorhanden,
   - Einstellungen, die Sie mit „Speichern …“ gesichert haben.
3. Benennen Sie den alten Ordner um (z. B. `…-alt`), statt ihn gleich zu löschen. Löschen Sie
   ihn erst, wenn mit dem neuen alles läuft.

PsychoPy selbst müssen Sie dafür nicht neu installieren.

## Wenn etwas nicht klappt

| Was passiert | Was Sie tun können |
|---|---|
| Windows blockiert die Installation | **Schritt 3**, Punkte 4 und 5 |
| Nach „Run“ passiert nichts | Ein paar Sekunden warten. Dann im **Runner**-Fenster nach roter Schrift schauen und uns ein Bildschirmfoto schicken (Windows-Taste + Umschalt + S). |
| Meldung „No module named pylsl“ | **Schritt 5** wiederholen, oder vorerst mit **„Testlauf ohne LSL“** arbeiten |
| Meldung „Die Konfiguration hat Fehler“ | Die Meldung nennt das Feld. Meist fehlt ein Pflichtbild (`*`) oder eine Zahl ist ungültig. |
| Das Aufgabenfenster erscheint auf dem falschen Monitor | Unter **Bildschirm** eine andere Nummer wählen |
| Das Aufgabenfenster hängt | **Esc** drücken. Hilft das nicht: im Runner-Fenster auf **Stop** (rotes Quadrat) klicken. |
| Die Aufgaben starten nicht, Meldungen mit „zip“ oder „Pfad“ | Die ZIP-Datei war nicht entpackt: **Schritt 2**, Punkt 4 |

Bei Fragen schicken Sie uns bitte ein Bildschirmfoto der Meldung und sagen Sie, welche Aufgabe
mit welcher Teilnehmer-ID lief.
