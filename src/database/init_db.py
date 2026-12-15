"""
Standalone Database Initialization Utility.
Runs table creation schemas for MySQL or fallback SQLite.
"""

from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[2]))

from src.database.db_manager import DatabaseManager

def main():
    print("Initializing Water Quality Analytics Database...")
    db = DatabaseManager()
    db.init_database()
    print("Database tables initialized successfully!")

if __name__ == "__main__":
    main()
