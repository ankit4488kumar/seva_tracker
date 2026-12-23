# Seva Tracker

A small web app where satsangis record their seva. Each satsangi signs in on their own phone or computer, presses **Start Seva** and **Stop Seva**, and the app saves the hours. Admins get a dashboard with totals for everyone.

Built with Python, Flask and SQLite. It runs on one computer, and other devices on the same Wi-Fi open it in a browser.

## Running it

On Mac or Linux:

```bash
./run_mac_linux.sh
```

The script does three things:

1. Creates a `.venv` the first time and installs `requirements.txt` (Flask and waitress).
2. Runs `import_satsangis.py`, which asks for the branch name and loads `data/satsangis.csv` into the database's `satsangis` table:

   ```
   Branch name for the satsangis in satsangis.csv [Noida]: Noida
   Imported 3 satsangis into branch 'Noida' (0 new, 3 updated).
   ```

   Press Enter to accept the suggested branch, which is the one most satsangis already have. If the import finds no valid satsangis, the app does not start. To skip the question, pass the branch: `./run_mac_linux.sh --branch Noida`.
3. Starts the server, which prints two addresses:

- **On this computer:** `http://127.0.0.1:5000`
- **On phones and laptops on the same Wi-Fi:** `http://<this computer's IP>:5000`

To run it by hand instead: `pip install -r requirements.txt`, then `python import_satsangis.py`, then `python app.py`.

| Environment variable | Default | Purpose |
|---|---|---|
| `SEVA_HOST` | `0.0.0.0` | Set to `127.0.0.1` to allow only this computer. |
| `SEVA_PORT` | `5000` | Port to listen on. |
| `SEVA_SECRET_KEY` | contents of `data/.secret_key` | Key that signs login cookies. It is created automatically on first run. |

## Managing satsangis: `data/satsangis.csv`

Everyone who can sign in is listed in this file:

```csv
hazri_id,username,password,is_admin
1001,ramesh.kumar,1985-06-21,Yes
1002,priya.sharma,1992-11-03,No
```

| Column | Rules |
|---|---|
| `hazri_id` | Whole number, unique per satsangi. Seva records are linked to this ID, so never reuse or change it. Older files that call this column `user_id` still work. |
| `username` | What the satsangi types to sign in. Not case-sensitive. |
| `password` | A date written as `YYYY-MM-DD`. |
| `is_admin` | `Yes` or `No`. A blank cell means `No`. |

- The file is re-read on every sign-in, so changes take effect without a restart.
- To add someone, add a row. They are added to the database `satsangis` table the next time you run `run_mac_linux.sh` or `import_satsangis.py`. If they sign in before that, they are added at sign-in with branch `Noida`, which the next import corrects.
- To remove someone, delete their row. They can no longer sign in, but their database row and past seva stay until you delete them from the database.
- A row with a bad ID, a blank username or a wrongly formatted password is skipped, and a warning appears in the terminal.
- You can edit the file in Excel. Save it as CSV.

### Adding a satsangi

1. Add a row to `data/satsangis.csv`, for example `1013,rahul.verma,1995-08-14,No`, and save. They can sign in straight away.
2. Load it into the `satsangis` table with the right branch. This works while the app is running:

   ```bash
   cd ~/Downloads/seva_tracker
   source .venv/bin/activate
   python import_satsangis.py
   ```

   The import lists them under "New:".

### Changing admin status

1. Change their `is_admin` to `Yes` or `No` in `satsangis.csv` and save. This takes effect on their next page load, because admin access is checked against the CSV.
2. Optional: run `python import_satsangis.py` to update the `is_admin` column in the table straight away. Otherwise the column updates at their next sign-in or the next start.

### Changing a single entry with SQL

For one satsangi, you can update the `satsangis` table directly:

```bash
cd ~/Downloads/seva_tracker
sqlite3 data/seva.db
```

```sql
-- Look up one satsangi
SELECT hazri_id, username, is_admin, branch FROM satsangis WHERE hazri_id = 1013;

-- Change one satsangi's branch
UPDATE satsangis SET branch = 'Delhi' WHERE hazri_id = 1013;

-- Change the is_admin column (1 = admin, 0 = not); also change the CSV, see below
UPDATE satsangis SET is_admin = 1 WHERE hazri_id = 1013;

.quit
```

What SQL can and can't do here, while sign-in is still checked against the CSV:

| Change | With SQL only | What to do |
|---|---|---|
| Branch of one satsangi | Works fully. | Use the `UPDATE ... SET branch` above. Note that the next `import_satsangis.py` sets the branch you type for **everyone** in the CSV, so it overwrites this. |
| Admin status | Only the database column changes; access does not. The next import or sign-in also resets the column from the CSV. | Change `is_admin` in the CSV. Use SQL only to make the column match straight away. |
| Adding a satsangi | Not possible. Sign-in reads the CSV, and the database needs a hashed password, which plain SQL can't create. | Add the row to the CSV, then run `import_satsangis.py`. |

Once sign-in moves to the database (see [Planned: moving to the database](#planned-moving-to-the-database)), SQL updates to `is_admin` will take effect directly.

## Using the app

**Satsangis**
- Sign in, choose **Seva at Home** or **SH (Satsang Hall)**, add optional details, and press **Start Seva**. Press **Stop Seva** when done.
- **My seva** shows their total hours and their last 50 sessions, and lets them download their own records as CSV.

**Logins**
- Many satsangis can be signed in at the same time, each on their own device.
- Each satsangi can be signed in on only one device at a time. Signing in on a second device signs the first one out.

**Admins** (`is_admin = Yes`) open the **Admin** page, which shows:
- A date range filter: last 7, 30 or 90 days, last 12 months, or all time.
- Summary tiles: total hours, number of sessions, satsangis who served in the range, and seva in progress right now.
- Charts of hours per day and hours per satsangi.
- A table of satsangis with seva in the selected range, most hours first.
- The 25 most recent sessions.
- **Download all records (CSV)**: every completed session, for all satsangis.

## Files

| Path | What it is |
|---|---|
| `app.py` | The whole server: sign-in, seva start and stop, admin dashboard, CSV export. |
| `import_satsangis.py` | Loads `satsangis.csv` into the database, asking for the branch. Run before `app.py`. |
| `schema.sql` | Database tables and the `v_seva_hours_by_user` view. Applied automatically on every start. |
| `templates/` | HTML pages: `login`, `dashboard`, `admin`, plus the shared `base` layout. |
| `static/` | `style.css`, `app.js` (date mask for the password field) and `admin.js` (charts, plain SVG with no libraries). |
| `data/seva.db` | SQLite database holding all seva records. **Back this file up.** |
| `data/seva_records.csv` | Copy of all completed seva, rewritten each time a seva is stopped. |
| `data/satsangis.csv` | The list of satsangis (see above). |
| `data/.secret_key` | Signs login cookies. If you delete it, everyone is signed out. |

### Database tables

- `satsangis` (called `users` before): `hazri_id`, `username`, `password_hash`, `is_admin` (1 = admin), `branch`, `created_at`, `login_token`.
  - Each import adds anyone in the CSV who is missing, and updates the username, password, `is_admin` and `branch` of everyone listed.
  - Rows not in the CSV are left alone, so their seva history is kept, and the import lists them.
  - Sign-in refreshes that one satsangi's details but never changes their branch.
- `seva_sessions`: `record_id`, `hazri_id`, `seva_type`, `seva_details`, `start_time`, `end_time`, `hours_of_seva`. While a seva is in progress, `end_time` is empty.

## Where satsangi details are checked

Today, `satsangis.csv` is the only source of truth:

- **Sign-in** compares the username and password with the CSV.
- **Admin rights** come from the CSV's `is_admin` column, re-read on every admin page load.
- **The admin list of satsangis** is built from the CSV.
- **The `satsangis` table**, including `is_admin`, is only a mirror. It is filled by the import and at sign-in so seva records can link to a person, and it is never used to validate anyone. Its `branch` column exists only in the database.

### Planned: moving to the database

The plan is for the database to become the source of truth. Steps:

1. **Add an `active` column** to `satsangis` (`is_admin` and `branch` are already there). Setting `active` to 0 replaces deleting a CSV row.
2. **Import the CSV** into `satsangis`. Done: `import_satsangis.py` does this before every start, with passwords stored hashed.
3. **Check sign-in** against `satsangis.password_hash` with `check_password_hash`, and check admin rights against `satsangis.is_admin`.
4. **Build the admin list** from `satsangis`, not the CSV.
5. **Keep the CSV only for bulk import**, either through `import_satsangis.py` or with an **Import CSV** button on the admin page, unless an admin screen to manage satsangis replaces it.

Seva history is unaffected because `seva_sessions.hazri_id` already holds the hazri ID.

Still to decide: after the switch, are satsangis added and changed by importing the CSV, or through an admin screen inside the app?
