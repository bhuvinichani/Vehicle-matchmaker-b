# Vehicle Matchmaker (Python + Streamlit)

A vehicle recommendation website for the Indian market. Enter your budget, vehicle type, fuel,
gearbox, seats, roads, daily usage and priorities. The app ranks 40 real vehicles (Maruti Suzuki,
Hyundai, Tata, Mahindra, Toyota, Kia, Honda, Renault, two-wheelers and commercial vehicles),
gives each a match score out of 100 and explains why it fits.

**Features**

- Recommendation engine with a transparent score (budget, usage, seats, road type, priorities)
- Over-budget vehicles never appear in the main results. Ones that start up to 15 % above budget appear in a separate list labelled "alternatives".
- Filters: budget, vehicle category (Hatchback, Sedan, SUV, MUV, Scooter, Motorcycle, …), fuel and transmission
- Vehicle cards with photo, ex-showroom price, fuel, gearbox, mileage/range, seats and match reasons
- **Details** pop-up: full specifications, score breakdown, data source, and a 3D model you can rotate
- **Compare** up to 3 vehicles side by side
- **Save** favourite vehicles during your session
- **Browse** the whole catalogue with filters and sorting
- **How it works** and **About** pages
- The live 3D hero car and the 3D models (Three.js) from the original project are still there
- Dark automotive theme with orange accents. It works on laptops, tablets and phones.

---

## 1. Run it on Windows with VS Code

1. Install **Python 3.10 or newer** from <https://www.python.org/downloads/>.
   During installation, tick **"Add python.exe to PATH"**.
2. Install **VS Code** from <https://code.visualstudio.com/> and add the **Python** extension (by Microsoft).
3. Unzip `vehicle-matchmaker-streamlit.zip`. In VS Code, choose **File → Open Folder…** and select the
   `vehicle-matchmaker-streamlit` folder (the one that contains `app.py`).
4. Open a terminal with **Terminal → New Terminal** and run these commands one at a time:

   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   python -m pip install -r requirements.txt
   python -m streamlit run app.py
   ```

   If PowerShell says *"running scripts is disabled"*, run this once and then activate again:
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
5. Your browser opens at <http://localhost:8501>. To stop the app, press **Ctrl + C** in the terminal.

The next time, you only need to run:

```powershell
.venv\Scripts\activate
python -m streamlit run app.py
```

(On macOS or Linux, use `python3` and `source .venv/bin/activate`.)

### Vehicle photos (one-time step)

The photos are openly licensed files from Wikimedia Commons. The **first time** a photo is shown
while you are online, the app downloads it, saves it in `assets/vehicles/` and records the author
and licence. After that, it works offline.

To download every photo at once, for example before uploading to GitHub, run:

```powershell
python scripts/download_images.py
```

When a vehicle has no verified photo, or the computer is offline, the card shows a clean labelled
placeholder. The app never shows a photo of a different car.

### Run the tests

```powershell
python -m pytest
```

There are 31 tests covering the recommendation logic, input validation, the catalogue data, the photo
pipeline (tested against a fake offline Wikimedia server) and the whole Streamlit app (Streamlit
AppTest).

---

## 2. Upload to GitHub

1. Create a free account at <https://github.com> and click **New repository**. Name it, for example,
   `vehicle-matchmaker`. Leave "Add a README" **unticked**. Click **Create repository**.
2. Install Git from <https://git-scm.com/download/win>, then restart VS Code.
3. In the VS Code terminal, inside the project folder, run:

   ```powershell
   python scripts/download_images.py      # optional: include the photos in the repository
   git init
   git add .
   git commit -m "Vehicle Matchmaker"
   git branch -M main
   git remote add origin https://github.com/YOUR-USERNAME/vehicle-matchmaker.git
   git push -u origin main
   ```

   Git might ask you to sign in to GitHub in the browser. Allow it.
   The included `.gitignore` keeps the `.venv` folder, cache files and secrets out of the repository.

**Easier option without commands:** in VS Code, open the **Source Control** panel (Ctrl + Shift + G) and
click **Publish to GitHub**.

---

## 3. Deploy free on Streamlit Community Cloud

1. Push the project to GitHub (step 2).
2. Go to <https://share.streamlit.io> and sign in with GitHub.
3. Click **Create app** → **Deploy a public app from GitHub**. Then choose:
   - Repository: `YOUR-USERNAME/vehicle-matchmaker`
   - Branch: `main`
   - Main file path: `app.py`
4. Click **Deploy**. After a minute or two, you get a public `https://….streamlit.app` link.

Streamlit Cloud installs `requirements.txt` and uses `.streamlit/config.toml` (theme and static
files) automatically. No API keys or paid services are needed.

---

## 4. Project structure

```
vehicle-matchmaker-streamlit/
├── app.py                  Pages and navigation (Home, Browse, Compare, Saved, How it works, About)
├── ui.py                   Reusable UI: vehicle cards, details pop-up, save/compare logic
├── matcher.py              Recommendation engine: input checks, filters, scoring, browse, compare
├── vehicle_data.py         The vehicle catalogue (prices, specs, sources, photo references)
├── images.py               Downloads, crops and caches photos; makes placeholders
├── viewer.py               Three.js 3D hero car and 3D vehicle models
├── requirements.txt        Python packages (streamlit, pillow, pytest)
├── .streamlit/config.toml  Dark/orange theme, bundled fonts, static file serving
├── assets/
│   ├── style.css           All custom styling (colours at the top)
│   └── vehicles/           Downloaded photos + credits.json + PHOTO_CREDITS.md
├── static/
│   ├── three.min.js        Three.js r128 (bundled so 3D works offline) + licence
│   └── fonts/              Inter and Instrument Serif fonts (SIL Open Font License)
├── scripts/download_images.py   Download all photos in one go
└── tests/                  test_matcher.py, test_images.py, test_app.py
```

## 5. How the recommendation works

1. `normalise_answers()` checks the input. Missing or invalid values get safe defaults, for example a budget of ₹8 lakh and 4 seats.
2. `passes_filters()` removes vehicles with the wrong type, fuel or gearbox, or with too few seats.
3. `score_vehicle()` gives points out of 100:

   | Factor      | Max | Idea |
   |-------------|-----|------|
   | Budget fit  | 30  | Within budget = 20–30 points. Stretch alternative = 8 |
   | Daily usage | 25  | Share of your usage needs that the vehicle suits |
   | Seating     | 15  | Enough seats, without being far too big |
   | Road type   | 10  | Ground clearance, highway ability or compact size |
   | Priorities  | 20  | Your top 3 priorities share these points |

4. `find_matches()` sorts by score. It returns the in-budget matches, then up to 3 alternatives, plus any notes for the user.

## 6. Data and accuracy

- Prices are **ex-showroom** ranges (base to top variant). They come from public Indian listings
  (V3Cars, Autocar India, CarWale/CarDekho, BikeWale, 91Trucks) and were checked mainly in
  **Oct–Nov 2026**. Each vehicle records its source and the month it was checked.
- `price_status` shows how reliable the price is:
  - **listed**: from a dated source
  - **approximate**: the listing date is unclear
  - **indicative**: not verified, a rough figure kept from the original project (bicycle, Bajaj RE, Tata Ace Gold, Intra V10, Starbus)
- Mileage figures are manufacturer-claimed (ARAI/MIDC) unless they are marked "owner-reported". Any value we could not verify shows **"Not verified"**. Nothing was guessed.
- Some photos show an earlier facelift of the same model. The caption says so.

To add a vehicle, copy one entry in `vehicle_data.py`, change the values and run `python -m pytest`.
The test `test_catalogue_is_valid` reports any missing or wrong fields.

*Student project, not affiliated with any manufacturer. Always confirm prices with a dealer.*

## New features: no-code admin + AI assistant

The project now stores the vehicle catalogue in `vehicle_matchmaker.db` (SQLite). On first run, the existing Python catalogue is copied into the database. After that, the Admin Dashboard lets an authorised editor add, update and delete records through Streamlit forms. Catalogue JSON can also be imported/exported. The website loads the database catalogue at startup, so restart/refresh the app after making catalogue changes.

### Run on Windows

1. Extract the ZIP file.
2. Open the extracted `vehicle-matchmaker-streamlit` folder in VS Code.
3. Open Terminal → New Terminal.
4. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   ```

5. Install dependencies:

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

6. Start the website:

   ```powershell
   python -m streamlit run app.py
   ```

7. Streamlit will show a local URL, normally `http://localhost:8501`. Open it in Chrome.

### Admin access

Select **Admin Dashboard** in the top navigation. For a classroom demo it is available without a password by default. To protect it, set an environment variable before starting Streamlit:

```powershell
$env:VM_ADMIN_PASSWORD="choose-a-strong-password"
python -m streamlit run app.py
```

Anyone with that password can manage the catalogue. Do not deploy an unprotected admin page publicly.

### AI assistant modes

The assistant works without an API key using its built-in Python fallback for catalogue lookups and common questions. To enable natural-language AI responses, set an OpenAI API key in the terminal before starting Streamlit:

```powershell
$env:OPENAI_API_KEY="your-api-key"
$env:OPENAI_MODEL="gpt-4o-mini"
python -m streamlit run app.py
```

An API key is optional and API usage may incur charges. Never commit the key to GitHub or place it in source code. Without the key, the assistant remains usable in offline/rule-based mode (except the app's existing optional Commons photo downloads).

### Database and backups

`vehicle_matchmaker.db` is created automatically beside `app.py`. Back up this file regularly, or use **Admin Dashboard → Import / export → Download catalogue JSON**. The first-run seed is only used when the database is empty. If you want to reset to the original catalogue, stop Streamlit and delete `vehicle_matchmaker.db`; it will be recreated from `vehicle_data.py` on the next run.
