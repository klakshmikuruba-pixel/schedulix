
import sqlite3

connection = sqlite3.connect("data/schedulix.db")

tables = connection.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
).fetchall()

print("\nDATABASE TABLES")
print("-------------------------")

for table in tables:
    print(table[0])

connection.close()
