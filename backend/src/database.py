"""MongoDB connection and client initialization."""

from dotenv import load_dotenv
import os
import threading
from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi

load_dotenv()

_mongo_client = None
_lock = threading.Lock()


def _create_mongo_client() -> MongoClient:
    """Build a MongoClient from MONGODB_URI, or from the DB_* variables when it is unset."""
    uri = os.environ.get("MONGODB_URI")
    if uri:
        if uri.startswith("mongodb+srv://"):
            return MongoClient(uri, server_api=ServerApi("1"))
        return MongoClient(uri)

    host = os.environ["DB_HOST"]
    username = os.environ["DB_USERNAME"]
    password = os.environ["DB_PASSWORD"]
    return MongoClient(
        f"mongodb+srv://{username}:{password}@{host}/?retryWrites=true&w=majority",
        server_api=ServerApi("1"),
    )


def get_mongo_client():
    global _mongo_client
    if _mongo_client is not None:
        return _mongo_client
    with _lock:
        if _mongo_client is None:
            _mongo_client = _create_mongo_client()
    return _mongo_client


# Backwards-compatible module-level alias used by api.py
class _LazyClient:
    """Proxy that defers MongoClient creation until first attribute access."""

    def __getattr__(self, name):
        return getattr(get_mongo_client(), name)

    def __getitem__(self, name):
        return get_mongo_client()[name]


mongo_client = _LazyClient()
