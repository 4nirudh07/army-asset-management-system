#!/usr/bin/env python
"""
simulate.py (standalone) — Run GPS + status simulation from the command line.

Usage:
    python simulate.py            # Simulate 50 random assets
    python simulate.py --batch 100
"""

import sys
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'army_asset_system.settings')
sys.path.insert(0, os.path.dirname(__file__))
django.setup()

from asset_app.simulate import run_simulation

if __name__ == '__main__':
    batch = 50
    for i, arg in enumerate(sys.argv):
        if arg in ('--batch', '-b') and i + 1 < len(sys.argv):
            try:
                batch = int(sys.argv[i + 1])
            except ValueError:
                pass

    print(f"Running simulation (batch size: {batch})…")
    updated, alerts = run_simulation(batch_size=batch)
    print(f"✓ Updated {updated} assets | {len(alerts)} new alerts generated")
    for a in alerts[:10]:
        print(f"  [{a['severity'].upper()}] {a['message']}")
    if len(alerts) > 10:
        print(f"  … and {len(alerts) - 10} more alerts")
