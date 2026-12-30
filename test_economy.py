import unittest,sqlite3
from economy import engine,extract
class Tests(unittest.TestCase):
 def setUp(self): self.c=sqlite3.connect(":memory:")
 def call(self,u,e,t,now=100000):
  r,d=engine(self.c,u,e,t,now); self.c.commit(); return r,d
 def test_open_duplicate(self):
  a,_=self.call("u1","1","افتتاح")
  self.assertIn("500",a)
  self.assertTrue(self.call("u1","1","افتتاح")[1])
  self.assertIn("500",self.call("u1","2","موجودی")[0])
 def test_transfer(self):
  self.call("u1","1","افتتاح"); self.call("u2","2","افتتاح")
  code=self.c.execute("SELECT code FROM accounts WHERE uid='u2'").fetchone()[0]
  self.call("u1","3","انتقال "+code+" 200")
  self.assertIn("300",self.call("u1","4","موجودی")[0])
  self.assertIn("700",self.call("u2","5","موجودی")[0])
 def test_daily(self):
  self.call("u1","1","افتتاح")
  self.call("u1","2","روزانه")
  self.assertIn("دقیقه",self.call("u1","3","روزانه")[0])
  self.assertIn("1500",self.call("u1","4","موجودی")[0])
 def test_extract(self):
  self.assertEqual(extract({"update":{"chat_id":"u1","new_message":{"message_id":"1","text":"افتتاح"}}})[1],"u1")
  self.assertIsNone(extract({"update":{"chat_id":"g1","new_message":{"message_id":"1","text":"افتتاح"}}}))
if __name__=="__main__": unittest.main()
