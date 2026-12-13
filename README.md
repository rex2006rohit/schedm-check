# SchedM-Check

Revised Schedule M (GMP) self-assessment tool: login, units, checklist, score, dashboard, AI CAPA, PDF report.

Files:

| File | Kaam |
| --- | --- |
| `app.py` | Poora app (login, pages) |
| `scoring.py` | Score ka formula aur bands |
| `ai_capa.py` | Gemini se CAPA suggestions |
| `report.py` | PDF report |
| `supabase_setup.sql` | Database tables + security rules (ek baar run karna hai) |
| `checklist_template.csv` | Checklist ka format + 8 DEMO rows (real Schedule M questions se replace karo) |
| `test_scoring.py` | Score aur PDF ka self-test |
| `setup_windows.bat`, `run_app.bat` | Windows pe setup aur app chalana |

## Windows pe setup (Windows Security band karne ki zaroorat nahi)

1. **Python** install karo: python.org se (ya Microsoft Store se). Installer me **"Add python.exe to PATH"** tick karo.
2. Is folder ko `C:\Users\<tumhara naam>\schedm-check` me rakho (zip ko "Extract All" karo).
3. **Command Prompt (cmd)** kholo (PowerShell nahi, taaki koi policy change na karni pade) aur likho:

```text
cd C:\Users\<tumhara naam>\schedm-check
setup_windows.bat
```

   Ya bas `setup_windows.bat` pe double-click karo.
4. Test: `venv\Scripts\activate.bat` ke baad `python test_scoring.py` -> "All tests passed" aana chahiye.

### Supabase (login + database)

1. supabase.com pe free account -> **New project**.
2. **SQL Editor -> New query**, `supabase_setup.sql` ka poora text paste karke **Run**.
3. **Table Editor -> checklist_items -> Insert -> Import data from CSV**: apni `checklist.csv` import karo (columns `checklist_template.csv` jaise). Pehle DEMO rows se test kar sakte ho.
4. **Settings -> API**: **Project URL** aur **anon public key** copy karo. (`service_role` key kabhi app me ya GitHub pe nahi.)
5. **Authentication -> Providers -> Email** on rakho. Testing me "Confirm email" off kar sakte ho, deploy ke time on karo.

### Keys daalna

`.streamlit\secrets.toml` ko Notepad me kholo aur `SUPABASE_URL`, `SUPABASE_KEY`, `GEMINI_API_KEY` bharo (Gemini key: aistudio.google.com).

### App chalana

`run_app.bat` double-click karo. Browser me `http://localhost:8501` khulega.

## Online (sab use kar sake)

1. GitHub pe repo banao aur code push karo. `secrets.toml` upload nahi hoti (`.gitignore` rokta hai).
2. share.streamlit.io -> New app -> repo chuno -> **Advanced settings -> Secrets** me wahi 3 lines paste karo -> Deploy.
3. Supabase -> Authentication -> URL Configuration me apna app link **Site URL** me daalo.

## Windows Security ke baare me

Is project ke kisi step me Defender, Firewall, SmartScreen ya antivirus band karne ki zaroorat nahi hai. Agar koi warning aaye:

- **SmartScreen "Windows protected your PC"** (downloaded `.bat` file pe): sirf us file pe jo tumne is project se li hai, **More info -> Run anyway**. Ya `.bat` ki jagah README ke commands khud cmd me type karo, tab warning aati hi nahi.
- **Firewall popup** `python.exe` ke liye: app sirf tumhare apne laptop (`localhost`) pe chalta hai, toh **Cancel / sirf Private network** chunna kaafi hai. Public network allow karne ki zaroorat nahi.
- **Defender kisi file ko flag kare**: Defender band mat karo, aur exclusion bhi mat lagao. Pehle dekho ki file kahan se aayi. Is project ke saare files plain text hain (`.py`, `.sql`, `.csv`, `.bat`, `.toml`). Koi `.exe`, crack ya "patch" kabhi download mat karo.
- **Controlled folder access** error (Documents/Desktop me likhne pe): protection band mat karo, project ko `C:\Users\<naam>\schedm-check` me rakho.
- **`running scripts is disabled`** error: yeh PowerShell me aata hai. cmd use karo, ya `py -m` se chalao (`py -m venv venv`, `venv\Scripts\python.exe -m streamlit run app.py`).

## Limits aur dhyan

- Browser refresh karne pe dobara login karna padta hai. Saved draft/answers database me safe rehte hain.
- Free Supabase project kuch din inactive rahe toh pause ho sakta hai. Viva se pehle ek baar khol ke check karo.
- Gemini ka model naam badal sakta hai. Error aaye toh `secrets.toml` me `GEMINI_MODEL = "..."` set karo (naam Google AI Studio docs me dekho).
- Notes me confidential info (company ke naam, patient data) mat likhna, kyunki AI CAPA ke liye note Gemini API ko jata hai.
- `checklist_template.csv` ke rows DEMO hain. Asli Schedule M ke clauses official document se hi bharo aur expert se verify karwao.
