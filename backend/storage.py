"""SQLite persistence; screenshots are served through an explicit endpoint only."""
import json
import sqlite3
import shutil
import re
from contextlib import contextmanager
from pathlib import Path


class Repository:
    def __init__(self, data: Path):
        self.data = data
        data.mkdir(parents=True, exist_ok=True)
        self.path = data / 'scans.sqlite3'
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS scans (id TEXT PRIMARY KEY, created TEXT, body TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS usage_ledger(id TEXT PRIMARY KEY, owner TEXT, created TEXT, status TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS notifications(id TEXT PRIMARY KEY, owner TEXT, status TEXT, created TEXT, is_read INTEGER DEFAULT 0)')
            db.execute("INSERT OR IGNORE INTO usage_ledger SELECT id,json_extract(body,'$.ownerId'),created,json_extract(body,'$.status') FROM scans")
            db.execute('CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, owner TEXT NOT NULL, url TEXT NOT NULL, body TEXT NOT NULL, UNIQUE(owner,url))')
            db.execute("CREATE INDEX IF NOT EXISTS scans_project ON scans(json_extract(body,'$.projectId'))")
        # A terminated local process cannot resume a browser task.
        for scan in self.history():
            if scan['status'] in ('queued', 'running'):
                scan.update(status='failed', failureReason='服务重启，原扫描已中断；请重新审查。')
                self.save(scan)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path)
        try:
            with db:
                yield db
        finally:
            db.close()

    def save(self, scan):
        with self.connect() as db:
            if scan.get('projectId'):
                if not db.execute('SELECT 1 FROM projects WHERE id=? AND owner=?',(scan['projectId'],scan.get('ownerId'))).fetchone():
                    scan['projectId']=None
            db.execute('INSERT INTO usage_ledger VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET status=excluded.status', (scan['id'],scan.get('ownerId'),scan['createdAt'],scan['status']))
            if scan['status'] in ('completed','failed','timeout','partial') and scan.get('ownerId'):
                db.execute('INSERT OR IGNORE INTO notifications(id,owner,status,created) VALUES(?,?,?,?)',(scan['id'],scan['ownerId'],scan['status'],scan['createdAt']))
            db.execute('INSERT OR REPLACE INTO scans VALUES (?, ?, ?)', (scan['id'], scan['createdAt'], json.dumps(scan, ensure_ascii=False)))

    def get(self, scan_id):
        with self.connect() as db:
            row = db.execute('SELECT body FROM scans WHERE id=?', (scan_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def history(self, owner_id=None):
        with self.connect() as db:
            if owner_id is None:
                rows = db.execute('SELECT body FROM scans ORDER BY created DESC LIMIT 100').fetchall()
            else:
                rows = db.execute("SELECT body FROM scans WHERE json_extract(body,'$.ownerId')=? ORDER BY created DESC LIMIT 100",(owner_id,)).fetchall()
        return [json.loads(row[0]) for row in rows]

    def scans_by_source(self, input_source):
        """Every scan for one input source, without the 100-row history window.

        Cleanup must see all imported tasks, not just the newest page of history.
        """
        with self.connect() as db:
            rows = db.execute("SELECT body FROM scans WHERE json_extract(body,'$.inputSource')=?",
                              (input_source,)).fetchall()
        return [json.loads(row[0]) for row in rows]

    def delete(self, scan_id):
        if not re.fullmatch(r'[a-f0-9]{32}', scan_id):
            raise ValueError('无效任务 ID')
        directory = self.data / scan_id
        # Delete only this validated task's artifacts; never follow a directory link.
        if directory.is_symlink():
            raise ValueError('任务目录不允许为链接')
        if directory.exists():
            shutil.rmtree(directory)
        with self.connect() as db:
            db.execute('DELETE FROM scans WHERE id=?', (scan_id,))
