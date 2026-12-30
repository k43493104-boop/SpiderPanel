import os,json,sqlite3,time,threading,logging,urllib.request,hashlib,hmac
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from economy import engine,extract,init
logging.basicConfig(level=logging.INFO)
token=os.getenv("RUBIKA_TOKEN","")
url=os.getenv("PUBLIC_URL",os.getenv("RENDER_EXTERNAL_URL","")).rstrip("/")
dbpath=os.getenv("DB_PATH","economy.db")
secret=os.getenv("HOOK_SECRET") or (hashlib.sha256(token.encode()).hexdigest() if token else "")
hook="/hook/"+secret
lock=threading.Lock()
def api(method,data):
    if not token: raise ValueError("Missing token")
    req=urllib.request.Request("https://botapi.rubika.ir/v3/"+token+"/"+method,data=json.dumps(data).encode(),headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=12) as r: result=json.load(r)
    if result.get("status")!="OK": raise ValueError(str(result.get("status")))
    return result.get("data",{})
def db():
    c=sqlite3.connect(dbpath,timeout=15)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA busy_timeout=15000")
    return c
def handle(data):
    parsed=extract(data)
    if not parsed: return
    chat,uid,event,raw=parsed
    with lock,db() as c:
        init(c)
        c.commit()
        c.execute("BEGIN IMMEDIATE")
        reply,duplicate=engine(c,uid,event,raw)
        c.commit()
    if reply and not duplicate:
        try: api("sendMessage",{"chat_id":chat,"text":reply})
        except Exception as e:
            logging.warning("Send failed: %s",type(e).__name__)
            # Do not retry an already applied transaction automatically.
def health():
    try:
        with db() as c: c.execute("SELECT 1")
        return {"ok":True,"configured":bool(token and url),"storage":"sqlite"}
    except Exception: return {"ok":False}
class Server(BaseHTTPRequestHandler):
    def log_message(self,fmt,*args): pass
    def do_GET(self):
        if self.path not in ("/","/healthz"): self.send_error(404); return
        body=json.dumps(health()).encode()
        self.send_response(200); self.send_header("Content-Type","application/json"); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        if not secret or not hmac.compare_digest(self.path,hook): self.send_error(404); return
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=1000000: raise ValueError()
            handle(json.loads(self.rfile.read(n)))
        except Exception as e:
            logging.warning("Webhook error: %s",type(e).__name__); self.send_error(503); return
        self.send_response(200); self.end_headers(); self.wfile.write(b'{}')
def register():
    if not token or not url: logging.warning("Set RUBIKA_TOKEN and PUBLIC_URL"); return
    while True:
        try:
            api("getMe",{})
            api("updateBotEndpoints",{"url":url+hook,"type":"ReceiveUpdate"})
            logging.info("Rubika endpoint registered")
            return
        except Exception as e:
            logging.warning("Registration failed: %s",type(e).__name__)
            time.sleep(60)
if __name__=="__main__":
    with db() as c: init(c)
    threading.Thread(target=register,daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0",int(os.getenv("PORT","10000"))),Server).serve_forever()
