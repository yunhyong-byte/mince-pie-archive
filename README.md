# The Head Archivist Will See You Now

A ten-case archival appraisal game for the fictional Mince Pie Archive. Each shift draws from 24 fictional donations and includes all three possible rulings.

## Launch

Use Python 3.10 or newer. From the project directory, run:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the local URL printed by Streamlit. On Windows, activate the environment using `.venv\Scripts\activate`.

## Edit the collection

Edit `donations.json` to change the deposit forms, tasting notes, rulings and explanations. Give each case a unique ID and a local image path. Use `passed`, `failed` or `pending` for the pickup test. Supply ingredient weights in a common unit for that pie, or use `null` for unknown weights. Use an empty ingredient array when no list was supplied. The two chart views calculate percentages from the same weights. Edits load at the start of the next shift.

## Scores

The app creates `rounds.sqlite3` in the project folder. Set `MINCE_ARCHIVE_DB` to use another writable path. Each shift is recorded once when the tenth stamp is applied. Keep the desk link, including its `desk` parameter, to retain the same personal best after a reload or when reopening the app. A reload starts a new shift if Streamlit opens a new session.
