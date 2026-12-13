"""Standalone database initializer and demo data seeder for CRMS."""
import pymysql
from app import CFG, init_db

if __name__ == '__main__':
    c = pymysql.connect(**CFG)
    with c.cursor() as k:
        k.execute("DROP DATABASE IF EXISTS crms")
    c.close()
    init_db()
    print("Database 'crms' initialized and seeded successfully.")
