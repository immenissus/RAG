import sqlite3
conn = sqlite3.connect(r'C:\Users\Alexey\.local\share\mimocode\mimocode.db')
c = conn.cursor()

# List tables
c.execute("SELECT name FROM sqlite_master WHERE type='table'")
print("=== TABLES ===")
for r in c.fetchall():
    print(r[0])

# Count rows in key tables
print("\n=== ROW COUNTS ===")
for t in ['session', 'message', 'part']:
    try:
        c.execute(f"SELECT COUNT(*) FROM {t}")
        print(f"{t}: {c.fetchone()[0]}")
    except Exception as e:
        print(f"{t}: error - {e}")

# Find all sessions from last 7 days
print("\n=== RECENT SESSIONS (last 7 days) ===")
import time
seven_days_ago = (time.time() - 7*24*3600) * 1000
c.execute("SELECT id, directory, title, time_created FROM session WHERE time_created > ? ORDER BY time_created DESC", (seven_days_ago,))
for r in c.fetchall():
    import datetime
    dt = datetime.datetime.fromtimestamp(r[3]/1000)
    print(f"{r[0]} | {r[2]} | {dt}")

conn.close()
