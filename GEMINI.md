# GEMINI.md

Regole di sviluppo e operatività per questo repository.

## 1. Stack e struttura
- **Python 3.9+**, type hints PEP 484 obbligatori, programmazione orientata agli oggetti (OOP).
- Struttura modulare con separazione netta tra interfaccia grafica, logica di business, configurazione e moduli dedicati (evitare file monolitici).
- **GUI:** solo **PyQt6** o **PySide6** (vietati Tkinter, CustomTkinter, Flet e altri).
- **CI/CD:** GitHub Actions, build multi-piattaforma con PyInstaller / NSIS (o configurazione equivalente del repository).
- **PHP, JavaScript, Java:** solo se richiesti esplicitamente per integrazioni esterne.

## 2. Interfaccia obbligatoria
Ogni finestra principale deve includere una `QMenuBar` con menu **Aiuto / Info**:
- **Informazioni:** `QMessageBox.about` con autore (`Enrico Martini`) e versione letta dinamicamente da `version.txt`.
- **Controlla Aggiornamenti:** verifica e download manuale delle nuove versioni.
- **Guida:** finestra o dialogo con la guida all'uso.

Ulteriori voci di menu vengono specificate di volta in volta.

## 3. Versioni, release e autoupdate
- `version.txt` nella root contiene la versione corrente (es. `1.0.0`).
- Ogni modifica funzionale o strutturale incrementa `version.txt` (patch o minor) in coerenza con il workflow di build/release del repository (es. `.github/workflows/release.yml` o `build-installers.yml`).
- **Autoupdate:** all'avvio, controllo in background tramite API GitHub Releases confrontando versione locale e remota; se disponibile una nuova release, mostra dialogo con changelog e conferma; esegue download e aggiornamento/riavvio senza bloccare la GUI.

## 4. Architettura Qt e qualità del codice
- **Mai** operazioni di I/O, rete, query pesanti o controllo aggiornamenti nel main thread: usare `QThread` o `QThreadPool`/`QRunnable` con segnali (`pyqtSignal` / `Signal`).
- Separare nettamente GUI (layout, widget, segnali), logica di business e modulo `updater`.
- **QSS:** fogli di stile centralizzati (`styles.qss` o modulo dedicato), spaziatura a multipli di 4/8 px, palette ad alto contrasto (WCAG AA) per tema chiaro e scuro, evitando widget di sistema non stilizzati.
- **Gestione errori:** intercettare eccezioni di rete e I/O; gestione silenziosa in background o `QMessageBox.warning`/`QMessageBox.critical` per azioni manuali, evitando crash non gestiti.
- Prima di modifiche strutturali, proporre un piano chiaro con file coinvolti, segnali/slot e worker thread.

## 5. Comandi di riferimento
- Avvio: `python src/main.py` (oppure l'entrypoint effettivo del progetto)
- Test: `pytest` (priorità a logica interna e modelli)
- Lint/format: `ruff check . --fix` (alternative: `black .`, `flake8 .`)
- Dipendenze: `pip freeze > requirements.txt`

## 6. Regole operative con l'agente e Git
- Lingua e stile: rispondi e commenta il codice in **italiano**, in modo diretto e asciutto (niente premesse, riepiloghi superflui o conclusioni di cortesia; per le correzioni mostra solo ciò che cambia).
- Metadati: per i nuovi file sorgente includi autore `Enrico Martini` e versione iniziale `0.0.1`; nei progetti con `version.txt`, quest'ultimo resta l'unica fonte di verità per la versione.
- Modelli Google: per integrazioni con modelli Google usa `google-genai`.
- Mantenere le modifiche circoscritte al task richiesto; non creare file di recap, note sparse o copie di backup se non richiesto esplicitamente.
- Verificare sempre firme di metodi, enum e differenze tra PyQt6 e PySide6 prima di usare API del framework.
- Non installare dipendenze o strumenti esterni non richiesti senza esplicita approvazione.
- Lavorare su branch: procedere con commit/push/merge verso `main` solo dopo aver verificato che `pytest` e `ruff` passino senza errori; in caso di fallimento, correggere prima del merge.