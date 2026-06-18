import os
import sqlite3
from flask import g

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'chrono_dominion.db')

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DB_PATH)
        db.row_factory = sqlite3.Row
    return db

def init_db(app=None):
    schema_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schema.sql')
    if app:
        with app.app_context():
            db = get_db()
            with open(schema_path, mode='r') as f:
                db.cursor().executescript(f.read())
            db.commit()
    else:
        conn = sqlite3.connect(DB_PATH)
        with open(schema_path, mode='r') as f:
            conn.cursor().executescript(f.read())
        conn.commit()
        conn.close()

def query_db(query, args=(), one=False):
    db = get_db()
    cur = db.execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv

def execute_db(query, args=()):
    db = get_db()
    cur = db.execute(query, args)
    db.commit()
    lastrowid = cur.lastrowid
    cur.close()
    return lastrowid

def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()
