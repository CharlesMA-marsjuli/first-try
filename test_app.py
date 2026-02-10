import tempfile
import unittest
from pathlib import Path

import server


class AppTest(unittest.TestCase):
    def test_init_db_creates_tables(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = server.DB_PATH
            server.DB_PATH = Path(tmp) / 'app.db'
            server.ensure_db()
            conn = server.db_conn()
            rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            names = {r[0] for r in rows}
            self.assertIn('raids', names)
            self.assertIn('registrations', names)
            conn.close()
            server.DB_PATH = old


if __name__ == '__main__':
    unittest.main()
