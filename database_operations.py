import os, psycopg
import secrets, hashlib, hmac
from datetime import timedelta, timezone
import datetime

DATABASE_URL = "postgresql://sig_ai_admin:Ruma~*2146@localhost:5432/sig_ai_authenticate"


def add_user(username, project, hashed_key, prefix):

    expires_at = datetime.datetime.now(timezone.utc) + timedelta(weeks=4)
    try:
        with psycopg.connect(DATABASE_URL) as conn:

            with conn.cursor() as cur:

                cur.execute(
                    """INSERT INTO sig_ai_users (id, user_name, project, api_key_hash, expires_at, permission_level) VALUES (%s, %s, %s, %s,%s,%s)""",
                    (prefix, username, project, hashed_key,expires_at,1)
                )
        conn.commit()
        conn.close()
        return 1
    except Exception as e:
        return 0

    

def create_user(username, project):
    if check_exists(username) == 1:
        return [0, "User exists"]
    prefix = secrets.token_hex(4)
    full_key = f"sig-ai_{prefix}_{secrets.token_urlsafe(32)}"
    hashed_key = hashlib.sha256(full_key.encode()).hexdigest()
    if add_user(username, project, hashed_key, prefix) == 1:
        return [1, "created successfully"]
    else:
        return [0,"Something went wrong"]


def check_exists(username):

    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * from sig_ai_users WHERE user_name = %s", (username,))
                data = cur.fetchall()
            conn.close()
        if len(data) == 0 or datetime.datetime.fromisoformat(data[0]) < datetime.datetime.now():
            return 0
        return 1
    except Exception as e:
        return 0
    


def validate_user(api_key):
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * from sig_ai_users WHERE id = %s", (api_key,))
                data = cur.fetchall()
        conn.close()
        hashed_input = hashlib.sha256(api_key.encode()).hexdigest()
        found = [d for d in data if hmac.compare_digest(hashed_input, d["api_hash_key"])]
        if len(found) == 0 or datetime.datetime.fromisoformat(found[0]) < datetime.datetime.now():
            return 0
        return 1
    except Exception as e:
        return 0


def create_session(username):
    session_id = secrets.token_urlsafe(32)
    expires = datetime.datetime.now(timezone.utc) + timedelta(hours = 4)
    hash = hashlib.sha256(session_id.encode()).hexdigest()
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO sig_ai_session (user_name, session_id, expires) VALUES (%s,%s,%s)",(username, hash, expires))
        conn.close()
    return session_id

def get_session(id):
    with psycopg.connection() as conn:
        row = conn.execute("""
            SELECT session_id, user_name, expires FROM sessions
            WHERE token_hash = %s
                AND expires_at > now()
        """, (hashlib.sha256(id.encode).hexdigest())).fetchone()
        if row:
            return row["user_name"]
        return None    