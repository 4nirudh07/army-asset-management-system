"""
mongo.py — MongoDB connection and CRUD helpers utilizing Object-Oriented Programming (OOP)
Demonstrates Classes, Constructors, Inheritance, Encapsulation, Setup.
"""

from pymongo import MongoClient, ASCENDING
from pymongo.errors import DuplicateKeyError
from django.conf import settings
import hashlib
from datetime import datetime


# ── OOP Database Base Class (Encapsulation, Constructor) ──────────────────────

class DatabaseConnection:
    """Base class for handling raw MongoDB connection."""
    def __init__(self, uri: str, db_name: str):
        # Private attribute __client (Encapsulation)
        self.__client = MongoClient(uri, serverSelectionTimeoutMS=5000)
        # Protected attribute _db
        self._db = self.__client[db_name]

    def get_db(self):
        """Getter for the protected database instance."""
        return self._db


# ── Child Class (Inheritance) ──────────────────────────────────────────────────

class AssetManager(DatabaseConnection):
    """Derived class handling all domain-specific CRUD Operations."""
    
    def __init__(self, uri: str, db_name: str):
        super().__init__(uri, db_name) # Call parent constructor
        self._ensure_indexes()

    def _ensure_indexes(self):
        db = self.get_db()
        db.assets.create_index([('asset_id', ASCENDING)], unique=True)
        db.users.create_index([('email', ASCENDING)], unique=True)
        db.alerts.create_index([('created_at', ASCENDING)])

    # ── Auth helpers ──
    def hash_password(self, password: str) -> str:
        return hashlib.sha256(password.encode()).hexdigest()

    def register_user(self, name: str, email: str, password: str):
        db = self.get_db()
        if db.users.find_one({'email': email}):
            return False, 'Email already registered.'
        db.users.insert_one({
            'name': name,
            'email': email,
            'password': self.hash_password(password),
            'created_at': datetime.utcnow(),
        })
        return True, 'Registration successful.'

    def authenticate_user(self, email: str, password: str):
        db = self.get_db()
        user = db.users.find_one({'email': email, 'password': self.hash_password(password)})
        return user

    # ── Asset CRUD ──
    def get_all_assets(self, filters=None, page=1, per_page=20):
        db = self.get_db()
        query = filters or {}
        total = db.assets.count_documents(query)
        skip = (page - 1) * per_page
        cursor = db.assets.find(query).sort('last_updated', -1).skip(skip).limit(per_page)
        assets = []
        for a in cursor:
            a['_id'] = str(a['_id'])
            assets.append(a)
        return assets, total

    def get_asset_by_id(self, asset_id: str):
        db = self.get_db()
        a = db.assets.find_one({'asset_id': asset_id})
        if a:
            a['_id'] = str(a['_id'])
        return a

    def insert_asset(self, data: dict):
        db = self.get_db()
        data['last_updated'] = datetime.utcnow()
        try:
            db.assets.insert_one(data)
            return True, 'Asset added successfully.'
        except DuplicateKeyError:
            return False, f"Asset ID '{data.get('asset_id')}' already exists."
        except Exception as e:
            return False, str(e)

    def update_asset(self, asset_id: str, data: dict):
        db = self.get_db()
        data['last_updated'] = datetime.utcnow()
        result = db.assets.update_one({'asset_id': asset_id}, {'$set': data})
        if result.matched_count:
            return True, 'Asset updated successfully.'
        return False, 'Asset not found.'

    def delete_asset(self, asset_id: str):
        db = self.get_db()
        result = db.assets.delete_one({'asset_id': asset_id})
        if result.deleted_count:
            return True, 'Asset deleted.'
        return False, 'Asset not found.'

    # ── Alert helpers ──
    def save_alerts(self, alerts: list):
        db = self.get_db()
        if alerts:
            db.alerts.delete_many({})
            db.alerts.insert_many(alerts)

    def get_alerts(self):
        db = self.get_db()
        return list(db.alerts.find({}, {'_id': 0}).sort('created_at', -1).limit(50))

    # ── Activity log ──
    def log_activity(self, asset_id: str, action: str, details: dict = None):
        db = self.get_db()
        db.activity_log.insert_one({
            'asset_id': asset_id,
            'action': action,
            'details': details or {},
            'timestamp': datetime.utcnow(),
        })

    def get_activity_log(self, limit=200):
        db = self.get_db()
        return list(db.activity_log.find({}, {'_id': 0}).sort('timestamp', -1).limit(limit))

    def get_distinct_years(self):
        db = self.get_db()
        # Get years with actual data
        pipeline = [
            {"$project": {"year": {"$year": "$last_updated"}}},
            {"$group": {"_id": "$year"}},
            {"$sort": {"_id": -1}}
        ]
        db_years = [r['_id'] for r in db.assets.aggregate(pipeline) if r['_id'] is not None]
        
        # Also include the last 8 years regardless of data (starting from current year)
        current_year = datetime.utcnow().year
        range_years = list(range(current_year, current_year - 8, -1))
        
        # Combine and unique
        all_years = sorted(list(set(db_years + range_years)), reverse=True)
        return all_years


# ── Global Singleton Instance Mapping ──────────────────────────────────────────

_manager = AssetManager(settings.MONGO_URI, settings.MONGO_DB_NAME)

get_db = _manager.get_db
register_user = _manager.register_user
authenticate_user = _manager.authenticate_user
get_all_assets = _manager.get_all_assets
get_asset_by_id = _manager.get_asset_by_id
insert_asset = _manager.insert_asset
update_asset = _manager.update_asset
delete_asset = _manager.delete_asset
save_alerts = _manager.save_alerts
get_alerts = _manager.get_alerts
log_activity = _manager.log_activity
get_activity_log = _manager.get_activity_log
get_distinct_years = _manager.get_distinct_years
