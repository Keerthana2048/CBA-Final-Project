"""MongoDB access. Uses a real server when MONGO_URI is set, otherwise an
in-memory mongomock database so the API runs with zero setup (dev only)."""
import logging
import uuid

from . import config

log = logging.getLogger("sportsphere")
_db = None


def get_db():
    global _db
    if _db is None:
        if config.MONGO_URI:
            from pymongo import MongoClient

            _db = MongoClient(config.MONGO_URI)[config.MONGO_DB]
            _db.users.create_index("email", unique=True)
            _db.matches.create_index([("tournament_id", 1), ("status", 1)])
        else:
            import mongomock

            log.warning("MONGO_URI not set: using in-memory database (data lost on restart).")
            _db = mongomock.MongoClient()[config.MONGO_DB]
            _db.users.create_index("email", unique=True)
    return _db


def reset_db():
    """Used by tests to start from a clean database."""
    global _db
    _db = None


def new_id() -> str:
    return uuid.uuid4().hex


def clean(doc):
    """Convert a Mongo document to an API dict (_id -> id)."""
    if doc is None:
        return None
    out = dict(doc)
    out["id"] = out.pop("_id")
    out.pop("password_hash", None)
    return out
