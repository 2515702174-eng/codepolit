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
