MoodPlant

Small desktop app to collect short user stories and analyze mood with an AI model.

Environment
- Copy your variables to `api.env` or set them in the OS environment.

Required environment variables (example keys):
- OPENAI_API_KEY or the key you already use in the file
- DB_HOST (default: localhost)
- DB_PORT (default: 3306)
- DB_USER (MySQL username)
- DB_PASSWORD (MySQL password)
- DB_NAME (default: moodplant)
  
XAMPP notes: if you're using XAMPP's MySQL locally, defaults are often:
- DB_HOST=127.0.0.1
- DB_PORT=3306
- DB_USER=root
- DB_PASSWORD=(empty)

The app will attempt to create the database and the `mood` table automatically when possible.

Database
The app expects a MySQL table named `mood` with columns:
- ID int AUTO_INCREMENT primary key
- raw_text text
- mood text
- description text
- created_at text

Install
Use the repository Python environment and install requirements:

```powershell
pip install -r requirements.txt
```

Run

```powershell
python mainPage.py
```

Notes
- If DB credentials are not provided the app will continue to work using an in-memory list only.
- `created_at` is stored as string in format "%Y-%m-%d %H:%M" to match the existing UI code.
