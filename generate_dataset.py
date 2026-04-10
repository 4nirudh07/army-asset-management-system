#!/usr/bin/env python
"""
generate_dataset.py — Generates assets.csv with 1000+ realistic military records.
Run once: python generate_dataset.py
"""

import csv
import random
import os
from datetime import datetime, timedelta

random.seed(42)

TYPES = ['Vehicle', 'Weapon', 'Equipment']
STATUSES = ['Active', 'Maintenance', 'Inactive']
STATUS_WEIGHTS = [0.65, 0.22, 0.13]

VEHICLE_NAMES = [
    'T-90 Battle Tank', 'BMP-2 Infantry Vehicle', 'BTR-80 APC',
    'BRDM-2 Scout Car', 'Mi-17 Helicopter', 'HAL Dhruv Chopper',
    'Arjun MBT Mk-II', 'Kestrel IFV', 'Smerch MLRS', 'Pinaka MLRS',
    'Light Strike Vehicle', 'LRSAM Launcher', 'ATGM Launcher Truck',
    'AAD Missile Vehicle','KA-226T Helicopter','Nishant UAV Carrier',
]
WEAPON_NAMES = [
    'AK-203 Rifle', 'INSAS Rifle', 'Dragunov SVD Sniper', 'Carl Gustav RR',
    'MRSAM Battery', 'Bofors FH-77 Gun', 'ATAG Howitzer', 'AAD Interceptor',
    'RPG-7 Launcher', 'L70 AA Gun', 'ZU-23 AA System', 'Mortar 81mm',
    'BRAHMOS Launcher', 'Spike ATGM', 'Pechora SAM System',
]
EQUIPMENT_NAMES = [
    'Satellite Comm Unit', 'Field Radio Set', 'Night Vision Goggles',
    'JTAC Laser Designator', 'EOD Robot', 'Mine Detector', 'Water Purifier',
    'Field Hospital Unit', 'Power Generator 25kVA', 'Surveillance Drone',
    'CBRN Detection Kit', 'GPS Tracker Module', 'Encrypted Laptop',
    'Tactical Tent System', 'Bridging Equipment',
]

ALL_NAMES = {
    'Vehicle': VEHICLE_NAMES,
    'Weapon': WEAPON_NAMES,
    'Equipment': EQUIPMENT_NAMES,
}

BASE_LOCATIONS = [
    'Northern Command HQ', 'Western Command HQ', 'Central Command HQ',
    'Southern Command HQ', 'Eastern Command HQ', 'South Western Command',
    'Training Command', 'Forward Base Alpha', 'Sector 4 Outpost'
]
MAINTENANCE_PRIORITIES = ['Low', 'Medium', 'High']

# India / South Asia operational zone
LAT_RANGE  = (10.5, 34.5)
LON_RANGE  = (68.5, 97.0)

BASE_DT = datetime(2025, 1, 1)


def random_dt():
    return BASE_DT + timedelta(
        days=random.randint(0, 450),
        hours=random.randint(0, 23),
        minutes=random.randint(0, 59),
    )


def generate():
    rows = []
    type_counters = {'Vehicle': 0, 'Weapon': 0, 'Equipment': 0}
    prefix_map = {'Vehicle': 'VEH', 'Weapon': 'WPN', 'Equipment': 'EQP'}

    for i in range(1200):
        atype = random.choices(TYPES, weights=[0.40, 0.30, 0.30])[0]
        type_counters[atype] += 1
        asset_id = f"{prefix_map[atype]}-{type_counters[atype]:04d}"
        name_pool = ALL_NAMES[atype]
        name = random.choice(name_pool) + f" #{random.randint(1, 99):02d}"
        status = random.choices(STATUSES, STATUS_WEIGHTS)[0]
        base_location = random.choice(BASE_LOCATIONS)
        priority = random.choice(MAINTENANCE_PRIORITIES)
        lat = round(random.uniform(*LAT_RANGE), 6)
        lon = round(random.uniform(*LON_RANGE), 6)
        fuel = round(random.uniform(5.0, 100.0), 2)
        last_updated = random_dt().strftime('%Y-%m-%d %H:%M:%S')

        rows.append([asset_id, name, atype, status, base_location, priority, lat, lon, fuel, last_updated])

    return rows


def main():
    out_path = os.path.join(os.path.dirname(__file__), 'dataset', 'assets.csv')
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    rows = generate()
    with open(out_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['asset_id', 'name', 'type', 'status', 'base_location', 'maintenance_priority', 'latitude', 'longitude', 'fuel_level', 'last_updated'])
        writer.writerows(rows)

    print(f"✓ Generated {len(rows)} records → {out_path}")


if __name__ == '__main__':
    main()
