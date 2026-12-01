"""Local account sessions: scrypt passwords, opaque HttpOnly cookies."""
import hashlib
import hmac
import secrets
import sqlite3
import time
from fastapi import HTTPException

COOKIE = 'codepilot_session'
TTL = 7 * 24 * 3600


def initialize(repo):
    with repo.connect() as db:
        db.execute('CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, username TEXT UNIQUE, salt TEXT, password_hash TEXT, created INTEGER)')
        db.execute('CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY, user_id TEXT, expires INTEGER)')
        for table, columns in {'users': {'email':'TEXT', 'nickname':"TEXT DEFAULT ''", 'bio':"TEXT DEFAULT ''"}, 'sessions': {'id':'TEXT', 'created':'INTEGER', 'last_active':'INTEGER'}}.items():
            existing={r[1] for r in db.execute('PRAGMA table_info('+table+')')}
            for name, kind in columns.items():
                if name not in existing: db.execute(f'ALTER TABLE {table} ADD COLUMN {name} {kind}')
        db.execute('CREATE UNIQUE INDEX IF NOT EXISTS users_email ON users(email COLLATE NOCASE)')
        db.execute('UPDATE sessions SET id=lower(hex(randomblob(16))) WHERE id IS NULL')
        db.execute('CREATE TABLE IF NOT EXISTS auth_attempts (address TEXT, created INTEGER)')


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()


def authenticate(repo, token):
    if not token:
        return None
    with repo.connect() as db:
        row = db.execute('SELECT u.id,u.username,u.created FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>?',
                         (hashlib.sha256(token.encode()).hexdigest(), int(time.time()))).fetchone()
        if row: db.execute('UPDATE sessions SET last_active=? WHERE token_hash=?',(int(time.time()),hashlib.sha256(token.encode()).hexdigest()))
    return dict(id=row[0], username=row[1], createdAt=row[2]) if row else None


def sign_in(repo, username, password, register, address):
    now = int(time.time())
    with repo.connect() as db:
        db.execute('DELETE FROM auth_attempts WHERE created<?', (now-60,))
        if db.execute('SELECT count(*) FROM auth_attempts WHERE address=?',(address,)).fetchone()[0] >= 10:
            raise HTTPException(429,'请求过于频繁，请一分钟后重试。')
        db.execute('INSERT INTO auth_attempts VALUES (?,?)',(address,now))
    with repo.connect() as db:
        if register:
            uid, salt = secrets.token_hex(16), secrets.token_hex(16)
            try:
                if db.execute('SELECT 1 FROM users WHERE email=? OR username=?',(username,username)).fetchone():
                    raise HTTPException(409,'邮箱或用户名已被使用。')
                db.execute('INSERT INTO users(id,username,salt,password_hash,created) VALUES (?,?,?,?,?)', (uid,username,salt,password_hash(password,salt),now))
                if '@' in username: db.execute('UPDATE users SET email=? WHERE id=?',(username,uid))
            except sqlite3.IntegrityError:
                raise HTTPException(409,'用户名已被使用。')
        else:
            row = db.execute('SELECT id,salt,password_hash FROM users WHERE username=? OR email=?',(username,username)).fetchone()
            calculated = password_hash(password,row[1] if row else '00'*16)
            if not row or not hmac.compare_digest(calculated,row[2]):
                raise HTTPException(401,'用户名或密码错误。')
            uid = row[0]
        token = secrets.token_urlsafe(32)
        db.execute('DELETE FROM sessions WHERE expires<=?',(now,))
        db.execute('INSERT INTO sessions(token_hash,user_id,expires,id,created,last_active) VALUES (?,?,?,?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),uid,now+TTL,secrets.token_hex(16),now,now))
    return token
