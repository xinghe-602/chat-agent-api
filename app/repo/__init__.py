import os

def get_repo():
    if os.getenv("DB_BACKEND","raw") == "orm":
        from . import orm as repo
    else:
        from . import raw as repo
    return repo