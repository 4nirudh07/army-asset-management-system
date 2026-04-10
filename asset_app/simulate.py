"""
simulate.py (module) — GPS movement & status simulation logic.
Called by views.simulate_view.
"""

import random
from datetime import datetime

from asset_app.mongo import get_db, save_alerts, log_activity


BOUNDS = {'lat_min': 10.0, 'lat_max': 35.0, 'lon_min': 68.0, 'lon_max': 97.0}
STATUSES = ['Active', 'Maintenance', 'Inactive']
STATUS_WEIGHTS = [0.70, 0.20, 0.10]


def run_simulation(batch_size: int = 50):
    """
    Randomly update latitude/longitude and fuel for a batch of assets.
    Returns (updated_count, alerts_list).
    """
    db = get_db()
    assets = list(db.assets.find({}, {'asset_id': 1, 'latitude': 1, 'longitude': 1,
                                       'fuel_level': 1, 'status': 1, 'name': 1})
                  .limit(batch_size))

    alerts = []
    updated = 0

    for asset in assets:
        aid = asset.get('asset_id', '')
        lat = float(asset.get('latitude', 20.0))
        lon = float(asset.get('longitude', 78.0))
        fuel = float(asset.get('fuel_level', 50.0))

        # GPS drift ±0.1 degrees
        new_lat = round(lat + random.uniform(-0.1, 0.1), 6)
        new_lon = round(lon + random.uniform(-0.1, 0.1), 6)

        # Fuel consumption
        new_fuel = round(max(0.0, fuel - random.uniform(0, 3.0)), 2)

        # Random status change (low probability)
        new_status = asset.get('status', 'Active')
        if random.random() < 0.05:
            new_status = random.choices(STATUSES, STATUS_WEIGHTS)[0]

        db.assets.update_one(
            {'asset_id': aid},
            {'$set': {
                'latitude': new_lat,
                'longitude': new_lon,
                'fuel_level': new_fuel,
                'status': new_status,
                'last_updated': datetime.utcnow(),
            }}
        )
        log_activity(aid, 'SIMULATE', {
            'lat': new_lat, 'lon': new_lon,
            'fuel': new_fuel, 'status': new_status,
        })
        updated += 1

        ts = datetime.utcnow()

        # Alert: low fuel
        if new_fuel < 25:
            alerts.append({
                'type': 'LOW_FUEL',
                'asset_id': aid,
                'name': asset.get('name', ''),
                'message': f"Low fuel ({new_fuel}%) on {asset.get('name', aid)}",
                'severity': 'danger',
                'created_at': ts,
            })

        # Alert: out of bounds
        if (new_lat < BOUNDS['lat_min'] or new_lat > BOUNDS['lat_max'] or
                new_lon < BOUNDS['lon_min'] or new_lon > BOUNDS['lon_max']):
            alerts.append({
                'type': 'OUT_OF_BOUNDS',
                'asset_id': aid,
                'name': asset.get('name', ''),
                'message': f"Asset {asset.get('name', aid)} out of bounds "
                           f"(lat={new_lat}, lon={new_lon})",
                'severity': 'danger',
                'created_at': ts,
            })

        # Alert: inactive
        if new_status == 'Inactive':
            alerts.append({
                'type': 'INACTIVE',
                'asset_id': aid,
                'name': asset.get('name', ''),
                'message': f"Asset {asset.get('name', aid)} is now INACTIVE",
                'severity': 'warning',
                'created_at': ts,
            })

    if alerts:
        save_alerts(alerts)

    return updated, alerts
