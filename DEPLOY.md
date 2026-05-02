# Deploy su Streamlit Cloud (gratuito)

## 1. Crea un repo GitHub

```bash
cd "bologna-events"
git init
git add .
git commit -m "Initial commit: Bologna Rental Intelligence MVP"
```

Vai su github.com → New repository → nome: `bologna-rental-intel` → Create
Poi:
```bash
git remote add origin https://github.com/TUO_USERNAME/bologna-rental-intel.git
git push -u origin main
```

## 2. Deploy su Streamlit Cloud

1. Vai su **share.streamlit.io**
2. Accedi con GitHub
3. "New app" → seleziona il repo → branch: main → file: app.py
4. Prima di fare Deploy, vai su **"Advanced settings" → Secrets**

## 3. Aggiungi i Secrets su Streamlit Cloud

Copia questo blocco nella sezione Secrets:

```toml
EVENTBRITE_TOKEN = "QF3UMMCAUJUMEORYWUVC"
TICKETMASTER_KEY = "xQagzGen8ZhdgM5GAAIBYpI6EgDt7gYB"
```

⚠️ **Importante**: il file `.streamlit/secrets.toml` NON viene caricato su GitHub
(è nel .gitignore). I secrets vanno inseriti manualmente nell'interfaccia di Streamlit Cloud.

## 4. Deploy

Clicca "Deploy!" — l'app sarà online in 2-3 minuti su un URL tipo:
`https://bologna-rental-intel.streamlit.app`

## Note

- Il piano gratuito di Streamlit Cloud è sufficiente per uso personale
- L'app si "addormenta" dopo 7 giorni di inattività (si risveglia al primo accesso)
- Per uso commerciale intensivo considera Streamlit Community Cloud Pro ($12/mese)
- Chiavi API Ticketmaster: limite 200 req/giorno (ampiamente sufficiente)
