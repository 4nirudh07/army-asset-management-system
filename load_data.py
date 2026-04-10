#!/usr/bin/env python
"""
load_data.py — Import assets.csv into MongoDB using Pandas + pymongo.

Usage:
    python load_data.py              # Insert new records (skip duplicates)
    python load_data.py --clear      # Clear existing data first, then import
"""

import sys
import os
import pandas as pd
from pymongo import MongoClient, ASCENDING
from pymongo.errors import DuplicateKeyError
from datetime import datetime

# ── Config ────────────────────────────────────────────────────────────────────
MONGO_URI    = 'mongodb://localhost:27017/'
MONGO_DB     = 'army_asset_db'
CSV_PATH     = os.path.join(os.path.dirname(__file__), 'dataset', 'assets.csv')

REQUIRED_COLS = ['asset_id', 'name', 'type', 'status', 'base_location', 'maintenance_priority', 'latitude', 'longitude',
                 'fuel_level', 'last_updated']

VALID_TYPES    = {'Vehicle', 'Weapon', 'Equipment'}
VALID_STATUSES = {'Active', 'Maintenance', 'Inactive'}
VALID_PRIORITIES = {'Low', 'Medium', 'High'}


def connect():
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    db = client[MONGO_DB]
    db.assets.create_index([('asset_id', ASCENDING)], unique=True)
    print(f"✓ Connected to MongoDB → {MONGO_DB}")
    return db


def load_csv(path: str) -> pd.DataFrame:
    if not os.path.exists(path):
        print(f"✗ CSV not found: {path}")
        print("  Run 'python generate_dataset.py' first to create the dataset.")
        sys.exit(1)

    df = pd.read_csv(path, dtype=str)
    # Validate columns
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        print(f"✗ CSV is missing columns: {missing}")
        sys.exit(1)

    # Coerce types
    df['latitude']   = pd.to_numeric(df['latitude'],   errors='coerce')
    df['longitude']  = pd.to_numeric(df['longitude'],  errors='coerce')
    df['fuel_level'] = pd.to_numeric(df['fuel_level'], errors='coerce').clip(0, 100)
    df['last_updated'] = pd.to_datetime(df['last_updated'], errors='coerce')

    # Drop rows with bad IDs or missing essentials
    before = len(df)
    df = df.dropna(subset=['asset_id', 'name', 'latitude', 'longitude', 'fuel_level'])
    df['asset_id'] = df['asset_id'].str.strip()
    df['name']     = df['name'].str.strip()
    df['type']     = df['type'].str.strip().str.title()
    df['status']   = df['status'].str.strip().str.title()
    df['base_location'] = df['base_location'].str.strip()
    df['maintenance_priority'] = df['maintenance_priority'].str.strip().str.title()

    df = df[df['type'].isin(VALID_TYPES)]
    df = df[df['status'].isin(VALID_STATUSES)]
    df = df[df['maintenance_priority'].isin(VALID_PRIORITIES)]
    df = df.drop_duplicates(subset=['asset_id'], keep='first')

    removed = before - len(df)
    if removed:
        print(f"  ⚠  Removed {removed} invalid/duplicate rows from CSV.")
    print(f"✓ Loaded {len(df)} valid records from {path}")
    return df


def insert(db, df: pd.DataFrame, clear: bool = False):
    if clear:
        result = db.assets.delete_many({})
        print(f"  ⚠  Cleared {result.deleted_count} existing records.")

    inserted = 0
    skipped  = 0
    errors   = 0

    for _, row in df.iterrows():
        doc = {
            'asset_id':     row['asset_id'],
            'name':         row['name'],
            'type':         row['type'],
            'status':       row['status'],
            'base_location': row['base_location'],
            'maintenance_priority': row['maintenance_priority'],
            'latitude':     float(row['latitude']),
            'longitude':    float(row['longitude']),
            'fuel_level':   float(row['fuel_level']),
            'last_updated': row['last_updated'].to_pydatetime()
                            if pd.notna(row['last_updated'])
                            else datetime.utcnow(),
        }
        try:
            db.assets.insert_one(doc)
            inserted += 1
        except DuplicateKeyError:
            skipped += 1
        except Exception as e:
            errors += 1
            print(f"  ✗ Error inserting {row['asset_id']}: {e}")

    return inserted, skipped, errors


def main():
    clear = '--clear' in sys.argv or '-c' in sys.argv

    print("=" * 55)
    print("  ARMY ASSET MONITORING — Dataset Loader")
    print("=" * 55)

    db = connect()
    df = load_csv(CSV_PATH)
    inserted, skipped, errors = insert(db, df, clear=clear)

    print()
    print(f"  ✓ Inserted : {inserted}")
    print(f"  ⚠ Skipped  : {skipped} (duplicates)")
    print(f"  ✗ Errors   : {errors}")
    total = db.assets.count_documents({})
    print(f"  ► Total in DB : {total}")
    print("=" * 55)
    print("Done. Start the server: python manage.py runserver")


if __name__ == '__main__':
    main()
