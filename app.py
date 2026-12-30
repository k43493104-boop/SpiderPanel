import os,json,sqlite3,time,threading,logging,urllib.request
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
logging.basicConfig(level=logging.INFO)
token=os.getenv("RUBIKA_TOKEN","")
url=os.getenv("RENDER_EXTERNAL_URL","").rstrip("/")
dbpath=os.getenv("DB_PATH","/tmp/economy.db")
lock=threading.Lock()
def api(method,data):
    if not token: raise ValueError("Missing token")
    req=urllib.request.Request("https://botapi.rubika.ir/v3/"+token+"/"+method,data=json.dumps(data).encode(),headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=10) as r: result=json.load(r)
    if result.get("status")!="OK": raise ValueError(str(result.get("status")))
    return result.get("data",{})
def db():
    c=sqlite3.connect(dbpath,timeout=10)
    c.execute("CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, balance INTEGER DEFAULT 0, bank INTEGER DEFAULT 0, daily INTEGER DEFAULT 0)")
    c.execute("CREATE TABLE IF NOT EXISTS seen(id TEXT PRIMARY KEY)")
    return c
def handle(data):
    u=data.get("update",data)
    m=u.get("new_message",u.get("message",{}))
    chat=u.get("chat_id") or m.get("chat_id")
    sender=m.get("sender_id") or u.get("sender_id")
    mid=m.get("message_id")
    text=(m.get("text") or "").strip().split()
    if not all([chat,sender,mid,text]): return
    cmd={"شروع":"/start","راهنما":"help","موجودی":"balance","بانک":"balance","روزانه":"daily","واریز":"deposit","برداشت":"withdraw","انتقال":"pay"}.get(text[0],text[0])
    with lock,db() as c:
        if c.execute("SELECT 1 FROM seen WHERE id=?",(str(mid),)).fetchone(): return
        c.execute("INSERT OR IGNORE INTO users(id) VALUES(?)",(sender,))
        bal,bank,daily=c.execute("SELECT balance,bank,daily FROM users WHERE id=?",(sender,)).fetchone()
        reply=None
        if cmd in ("/start","help"):
            reply="🏦 ربات اقتصاد\nموجودی | بانک | روزانه\nواریز 100 | برداشت 100\nانتقال شناسه_کاربر مبلغ\nسکه‌ها مجازی هستند."
        elif cmd=="balance": reply=f"🪙 کیف: {bal}\n🏦 بانک: {bank}"
        elif cmd=="daily":
            now=int(time.time())
            if now-daily<86400: reply=f"⏳ {((86400-now+daily)//3600)+1} ساعت دیگر."
            else:
                c.execute("UPDATE users SET balance=balance+100,daily=? WHERE id=?",(now,sender))
                reply="🎁 100 سکه دریافت کردی!"
        elif cmd in ("deposit","withdraw","pay"):
            try:
                n=int(text[-1])
                if not 0<n<=1000000000: raise ValueError()
                if cmd=="deposit" and len(text)==2 and bal>=n:
                    c.execute("UPDATE users SET balance=balance-?,bank=bank+? WHERE id=?",(n,n,sender))
                elif cmd=="withdraw" and len(text)==2 and bank>=n:
                    c.execute("UPDATE users SET bank=bank-?,balance=balance+? WHERE id=?",(n,n,sender))
                elif cmd=="pay" and len(text)==3 and text[1]!=sender and bal>=n and c.execute("SELECT 1 FROM users WHERE id=?",(text[1],)).fetchone():
                    c.execute("UPDATE users SET balance=balance-? WHERE id=?",(n,sender))
                    c.execute("UPDATE users SET balance=balance+? WHERE id=?",(n,text[1]))
                else: raise ValueError()
                reply="✅ انجام شد."
            except (ValueError,IndexError): reply="❌ مبلغ یا شناسه نامعتبر است."
        c.execute("INSERT INTO seen(id) VALUES(?)",(str(mid),))
        c.commit()
    if reply: api("sendMessage",{"chat_id":chat,"text":reply})
class Server(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/","/healthz"): self.send_error(404); return
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
    def do_POST(self):
        if not token or self.path!="/hook": self.send_error(404); return
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<1000000: raise ValueError()
            handle(json.loads(self.rfile.read(n)))
        except Exception as e:
            logging.warning("Webhook error: %s",type(e).__name__); self.send_error(503); return
        self.send_response(200); self.end_headers(); self.wfile.write(b"{}")
def register():
    if not token or not url: logging.warning("Bot not configured"); return
    try:
        api("getMe",{})
        api("updateBotEndpoints",{"url":url+"/hook","type":"ReceiveUpdate"})
        logging.info("Endpoint registered")
    except Exception as e: logging.warning("Registration failed: %s",str(e)[:120])
if __name__=="__main__":
    with db(): pass
    threading.Thread(target=register,daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0",int(os.getenv("PORT","10000"))),Server).serve_forever()
