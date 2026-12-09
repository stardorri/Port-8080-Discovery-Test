import unittest, tempfile, sqlite3
from pathlib import Path
from enhanced.database import Database
from enhanced.analysis import prioritize
from enhanced.scanner import scan

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'test.db'; self.db=Database(self.path); self.host='127.0.0.1'
    def tearDown(self): self.db.close(); self.tmp.cleanup()
    def save(self,status='open',port=8080): return self.db.save(self.host,[(self.host,port,status)])
    def test_persistence(self):
        self.save(); self.db.close(); self.db=Database(self.path); self.assertEqual(len(self.db.history(self.host)),1)
    def test_score(self):
        self.save('closed_or_filtered',8081); self.save('open',8081); self.assertEqual(self.db.history(self.host,70)[0][-1],70)
    def test_unknown(self): self.assertEqual(prioritize([],[(self.host,8080,'open')]),[])
    def test_injection(self):
        self.save(); self.assertEqual(self.db.history("' OR 1=1 --"),[])
    def test_foreign_key(self):
        with self.assertRaises(sqlite3.IntegrityError): self.db.note(999,'test')
    def test_rollback(self):
        with self.assertRaises(sqlite3.IntegrityError): self.save('invalid')
        self.assertEqual(self.db.conn.execute('SELECT count(*) FROM scan_sessions').fetchone()[0],0)
    def test_retention(self):
        sid=self.save(); self.db.note(sid,'test'); self.db.conn.execute("UPDATE scan_sessions SET created_at='2000-01-01'"); self.db.conn.commit(); self.assertEqual(self.db.purge(30),1); self.assertEqual(self.db.conn.execute('SELECT count(*) FROM analyst_notes').fetchone()[0],0)
    def test_scope(self):
        with self.assertRaises(ValueError): scan('192.0.2.1',80,80)
    def test_range(self):
        with self.assertRaises(ValueError): scan(self.host,1,1000)
    def test_index(self):
        plan=self.db.conn.execute('EXPLAIN QUERY PLAN SELECT * FROM observations WHERE severity>=?',(50,)).fetchall(); self.assertIn('idx_observations_severity',str(plan))
