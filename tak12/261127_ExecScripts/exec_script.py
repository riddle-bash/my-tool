import re
import subprocess
import sys
from pathlib import Path

# SERVER = "125.212.225.164,31433"
# DATABASE = "QuizSystem"
# USER = "contuhocweb"
# PASSWORD = "contuhoc123@Abc"

SERVER = r"HAINAM\SQLEXPRESS"
DATABASE = "QuizSystem"
USER = "nam"
PASSWORD = "nam"

FOLDER = Path(__file__).parent


def sort_key(path: Path):
    # Filenames look like: 20261125-10_Workspace_Skills.sql
    # Sort by date, then by the sequence number as an integer (so 2 < 10).
    m = re.match(r"(\d{8})-(\d+)", path.name)
    if m:
        return (m.group(1), int(m.group(2)), path.name)
    return ("99999999", 0, path.name)


def main():
    sql_files = sorted(FOLDER.glob("*.sql"), key=sort_key)
    if not sql_files:
        print("No .sql files found.")
        return

    print(f"Found {len(sql_files)} scripts. Execution order:")
    for f in sql_files:
        print(f"  {f.name}")

    answer = input("\nProceed? (y/n): ").strip().lower()
    if answer != "y":
        print("Aborted.")
        return

    for i, f in enumerate(sql_files, 1):
        print(f"\n[{i}/{len(sql_files)}] Running {f.name} ...")
        result = subprocess.run(
            [
                "sqlcmd",
                "-S", SERVER,
                "-d", DATABASE,
                "-U", USER,
                "-P", PASSWORD,
                "-I",               # SET QUOTED_IDENTIFIER ON (sqlcmd defaults to OFF, unlike SSMS)
                "-C",               # trust server certificate
                "-b",               # exit with error code on SQL error
                "-i", str(f),
            ],
            capture_output=True,
            text=True,
        )
        if result.stdout.strip():
            print(result.stdout.strip())
        if result.returncode != 0:
            print(result.stderr.strip())
            print(f"\n❌ FAILED on {f.name} (exit code {result.returncode}). Stopping.")
            sys.exit(1)
        print(f"✅ {f.name} done.")

    print(f"\n🎉 All {len(sql_files)} scripts executed successfully.")


if __name__ == "__main__":
    main()
