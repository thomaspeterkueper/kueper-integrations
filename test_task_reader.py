import unittest, uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock
from task_reader import reader, SQL

class ReaderTests(unittest.TestCase):
    def test_projection_and_cleanup(self):
        conn=MagicMock(); cur=conn.cursor.return_value.__enter__.return_value
        ident=str(uuid.uuid4()); token=str(uuid.uuid4())
        cur.fetchone.return_value=(ident,'demo','example/demo','running',False,'a'*40,'worker',token,datetime.now(timezone.utc),True)
        result=reader(lambda:conn)(ident)
        self.assertEqual(result['id'],ident)
        self.assertTrue(result['payload']['allow_repository_changes'])
        cur.execute.assert_any_call(SQL,(ident,))
        conn.rollback.assert_called_once(); conn.close.assert_called_once()
    def test_missing(self):
        conn=MagicMock(); conn.cursor.return_value.__enter__.return_value.fetchone.return_value=None
        self.assertIsNone(reader(lambda:conn)(str(uuid.uuid4())))
        conn.close.assert_called_once()
    def test_failure_cleanup(self):
        conn=MagicMock(); conn.cursor.return_value.__enter__.return_value.execute.side_effect=OSError()
        with self.assertRaises(OSError): reader(lambda:conn)(str(uuid.uuid4()))
        conn.close.assert_called_once()
