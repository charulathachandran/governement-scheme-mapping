import sqlite3

conn = sqlite3.connect('database.db')
c = conn.cursor()
c.execute('CREATE TABLE IF NOT EXISTS valid_aadhar (aadhar_number TEXT PRIMARY KEY)')

# Sample: Add 50 dummy Aadhar numbers
for i in range(100000000000, 100000000050):  # 12-digit numbers
    c.execute("INSERT OR IGNORE INTO valid_aadhar (aadhar_number) VALUES (?)", (str(i),))

conn.commit()
conn.close()
