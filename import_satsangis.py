"""
Load data/satsangis.csv into the database's satsangis table, asking which branch
the satsangis in the file belong to.

    python import_satsangis.py                 # asks for the branch name
    python import_satsangis.py --branch Noida  # no question (for scripts)

run_mac_linux.sh runs this first, then starts app.py.
"""
import argparse
import sys

import app   # importing app also creates or upgrades the database


def most_used_branch():
    """Suggest the branch most satsangis already have, or the default for a new database."""
    with app.app.app_context():
        row = app.get_db().execute(
            "SELECT branch FROM satsangis GROUP BY branch ORDER BY COUNT(*) DESC LIMIT 1"
        ).fetchone()
    return row["branch"] if row else app.DEFAULT_BRANCH


def ask_branch():
    suggested = most_used_branch()
    while True:
        try:
            answer = input(f"Branch name for the satsangis in satsangis.csv [{suggested}]: ").strip()
        except EOFError:   # no keyboard (e.g. started from another program): use the suggestion
            print()
            return suggested
        branch = answer or suggested
        if len(branch) <= 100:
            return branch
        print("Please keep the branch name under 100 characters.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--branch", help="branch name to set for everyone in satsangis.csv")
    args = parser.parse_args()

    branch = (args.branch or "").strip() or ask_branch()
    added, updated, not_in_csv = app.import_satsangis(branch)

    if not added and not updated:
        print(f"No valid satsangis found in {app.SATSANGIS_CSV}. Nothing was imported.")
        return 1
    print(f"Imported {len(added) + len(updated)} satsangis into branch '{branch}' "
          f"({len(added)} new, {len(updated)} updated).")
    if added:
        print("  New: " + ", ".join(added))
    if not_in_csv:
        print("  In the database but not in satsangis.csv (left unchanged, cannot sign in): "
              + ", ".join(not_in_csv))
    return 0


if __name__ == "__main__":
    sys.exit(main())
