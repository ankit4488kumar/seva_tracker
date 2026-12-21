# Seva Tracker

A small web app where satsangis record their seva. Each satsangi signs in on their own phone or computer, presses **Start Seva** and **Stop Seva**, and the app saves the hours. Admins get a dashboard with totals for everyone.

Built with Python, Flask and SQLite. It runs on one computer, and other devices on the same Wi-Fi open it in a browser.

## Running it

On Mac or Linux:

```bash
./run_mac_linux.sh
```

The script creates a `.venv` the first time, installs `requirements.txt` (Flask and waitress), and starts the server. When it starts, it prints two addresses:

- **On this computer:** `http://127.0.0.1:5000`
- **On phones and laptops on the same Wi-Fi:** `http://<this computer's IP>:5000`

To run it by hand instead: `pip install -r requirements.txt`, then `python app.py`.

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
- To add someone, add a row. To remove someone, delete their row; their past seva stays in the database.
- A row with a bad ID, a blank username or a wrongly formatted password is skipped, and a warning appears in the terminal.
- You can edit the file in Excel. Save it as CSV.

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
| `schema.sql` | Database tables and the `v_seva_hours_by_user` view. Applied automatically on every start. |
| `templates/` | HTML pages: `login`, `dashboard`, `admin`, plus the shared `base` layout. |
| `static/` | `style.css`, `app.js` (date mask for the password field) and `admin.js` (charts, plain SVG with no libraries). |
| `data/seva.db` | SQLite database holding all seva records. **Back this file up.** |
| `data/seva_records.csv` | Copy of all completed seva, rewritten each time a seva is stopped. |
| `data/satsangis.csv` | The list of satsangis (see above). |
| `data/.secret_key` | Signs login cookies. If you delete it, everyone is signed out. |

### Database tables

- `users`: `user_id` (the hazri ID), `username`, `password_hash`, `created_at`, `login_token`. A row is created or updated each time a satsangi signs in.
- `seva_sessions`: `record_id`, `user_id`, `seva_type`, `seva_details`, `start_time`, `end_time`, `hours_of_seva`. While a seva is in progress, `end_time` is empty.

## Where satsangi details are checked

Today, `satsangis.csv` is the only source of truth:

- **Sign-in** compares the username and password with the CSV.
- **Admin rights** come from the CSV's `is_admin` column, re-read on every admin page load.
- **The admin list of satsangis** is built from the CSV.
- **The `users` table** is only a mirror. It is filled at sign-in so seva records can link to a person, and it is never used to validate anyone.

### Planned: moving to the database

The plan is for the database to become the source of truth. Steps:

1. **Add columns** to `users`: `is_admin` and `active`. Setting `active` to 0 replaces deleting a CSV row.
2. **Import the CSV** into `users` in one go. Today, people appear in the database only after their first sign-in, so anyone who hasn't signed in yet would otherwise be locked out. Passwords are stored hashed.
3. **Check sign-in** against `users.password_hash` with `check_password_hash`, and check admin rights against `users.is_admin`.
4. **Build the admin list** from `users`, not the CSV.
5. **Keep the CSV only for bulk import**, either at startup or with an **Import CSV** button on the admin page, unless an admin screen to manage satsangis replaces it.

Seva history is unaffected because `seva_sessions.user_id` already holds the hazri ID.

Still to decide: after the switch, are satsangis added and changed by importing the CSV, or through an admin screen inside the app?
