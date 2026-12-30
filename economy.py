"""Persian virtual economy engine. Standard library only."""
import sqlite3,time,random,secrets,hashlib,hmac

HELP="""🏦 ربات اقتصاد
افتتاح — ساخت حساب
پروفایل — اطلاعات حساب
موجودی — کیف و بانک
روزانه — جایزه روزانه
کار — درآمد ساعتی
واریز مبلغ | برداشت مبلغ
انتقال کد_حساب مبلغ
ثروتمندان — جدول برترین‌ها
فروشگاه | خرید شماره
تاس مبلغ — بازی شانس
راهنما — این فهرست
همه سکه‌ها مجازی هستند."""

SHOP={1:("تاج طلایی",5000),2:("خانه مجازی",12000),3:("ماشین مجازی",8000),4:("مدال نقره",2000)}
def init(c):
    for statement in (
        "CREATE TABLE IF NOT EXISTS accounts(uid TEXT PRIMARY KEY, code TEXT UNIQUE NOT NULL, wallet INTEGER NOT NULL DEFAULT 500 CHECK(wallet>=0), bank INTEGER NOT NULL DEFAULT 0 CHECK(bank>=0), daily INTEGER NOT NULL DEFAULT 0, worked INTEGER NOT NULL DEFAULT 0, created INTEGER NOT NULL)",
        "CREATE TABLE IF NOT EXISTS inventory(uid TEXT NOT NULL, item INTEGER NOT NULL, PRIMARY KEY(uid,item))",
        "CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, reply TEXT)",
        "CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY AUTOINCREMENT, uid TEXT NOT NULL, delta INTEGER NOT NULL, kind TEXT NOT NULL, created INTEGER NOT NULL)",
    ):
        c.execute(statement)
def amount(s):
    n=int(s.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩","01234567890123456789")).replace(",","").replace("٬",""))
    if not 0<n<=1000000000: raise ValueError()
    return n
def engine(c,uid,event,raw,now=None):
    now=int(time.time()) if now is None else now
    init(c)
    old=c.execute("SELECT reply FROM events WHERE id=?",(event,)).fetchone()
    if old: return old[0],True
    p=raw.strip().split()
    if not p: return None,False
    cmd=p[0].lstrip("/").lower()
    alias={"شروع":"help","start":"help","راهنما":"help","help":"help","افتتاح":"open","open":"open","پروفایل":"profile","موجودی":"balance","balance":"balance","بانک":"balance","روزانه":"daily","daily":"daily","کار":"work","work":"work","واریز":"deposit","deposit":"deposit","برداشت":"withdraw","withdraw":"withdraw","انتقال":"pay","pay":"pay","ثروتمندان":"top","فروشگاه":"shop","خرید":"buy","تاس":"dice"}
    cmd=alias.get(cmd,cmd)
    if cmd not in alias.values(): return None,False
    row=c.execute("SELECT code,wallet,bank,daily,worked FROM accounts WHERE uid=?",(uid,)).fetchone()
    def change(w,b=0,kind="change"):
        c.execute("UPDATE accounts SET wallet=wallet+?,bank=bank+? WHERE uid=?",(w,b,uid))
        c.execute("INSERT INTO ledger(uid,delta,kind,created) VALUES(?,?,?,?)",(uid,w+b,kind,now))
    if cmd=="help": reply=HELP
    elif cmd=="open":
        if row: reply="حساب شما قبلاً افتتاح شده است."
        else:
            code=secrets.token_hex(4).upper()
            c.execute("INSERT INTO accounts(uid,code,created) VALUES(?,?,?)",(uid,code,now))
            reply="🎉 حساب افتتاح شد!\nکد حساب: "+code+"\nهدیه شروع: 500 سکه"
    elif not row: reply="ابتدا دستور «افتتاح» را بفرست."
    else:
        code,wallet,bank,daily,worked=row
        if cmd in ("balance","profile"):
            reply=f"👤 کد حساب: {code}\n🪙 کیف: {wallet:,}\n🏦 بانک: {bank:,}\n💰 مجموع: {wallet+bank:,}"
            if cmd=="profile":
                items=c.execute("SELECT item FROM inventory WHERE uid=?",(uid,)).fetchall()
                reply+="\n🎒 دارایی: "+("، ".join(SHOP[x[0]][0] for x in items if x[0] in SHOP) or "نداری")
        elif cmd in ("daily","work"):
            last,period,reward=(daily,86400,1000) if cmd=="daily" else (worked,3600,random.randint(100,300))
            if last and now-last<period: reply=f"⏳ {((period-now+last)+59)//60} دقیقه دیگر."
            else:
                col="daily" if cmd=="daily" else "worked"
                c.execute(f"UPDATE accounts SET {col}=? WHERE uid=?",(now,uid))
                change(reward,kind=cmd)
                reply=f"🎁 {reward} سکه گرفتی."
        elif cmd=="top":
            rows=c.execute("SELECT code,wallet+bank AS total FROM accounts ORDER BY total DESC,code LIMIT 10").fetchall()
            reply="🏆 ثروتمندان\n"+"\n".join(f"{i}. {r[0]} — {r[1]:,}" for i,r in enumerate(rows,1))
        elif cmd=="shop": reply="🛒 فروشگاه\n"+"\n".join(f"{k}. {v[0]} — {v[1]:,} سکه" for k,v in SHOP.items())+"\nخرید شماره"
        elif cmd in ("deposit","withdraw","pay","buy","dice"):
            try:
                if len(p)!=(3 if cmd=="pay" else 2): raise ValueError()
                n=amount(p[-1])
                if cmd=="deposit":
                    if wallet<n: raise ValueError()
                    change(-n,n,cmd); reply="🏦 واریز شد."
                elif cmd=="withdraw":
                    if bank<n: raise ValueError()
                    change(n,-n,cmd); reply="🪙 برداشت شد."
                elif cmd=="pay":
                    target=c.execute("SELECT uid FROM accounts WHERE code=?",(p[1].upper(),)).fetchone()
                    if not target or target[0]==uid or wallet<n: raise ValueError()
                    change(-n,kind=cmd)
                    c.execute("UPDATE accounts SET wallet=wallet+? WHERE uid=?",(n,target[0]))
                    c.execute("INSERT INTO ledger(uid,delta,kind,created) VALUES(?,?,?,?)",(target[0],n,"received",now))
                    reply=f"💸 {n:,} سکه منتقل شد."
                elif cmd=="buy":
                    if n not in SHOP or wallet<SHOP[n][1] or c.execute("SELECT 1 FROM inventory WHERE uid=? AND item=?",(uid,n)).fetchone(): raise ValueError()
                    change(-SHOP[n][1],kind=cmd)
                    c.execute("INSERT INTO inventory(uid,item) VALUES(?,?)",(uid,n))
                    reply="🛒 خرید انجام شد."
                else:
                    if wallet<n: raise ValueError()
                    win=random.randint(1,6)==6
                    change(n if win else -n,kind=cmd)
                    reply=f"🎲 {'بردی' if win else 'باختی'}! {n:,} سکه."
            except (ValueError,IndexError): reply="❌ مبلغ، شماره یا کد حساب نامعتبر است؛ موجودی را بررسی کن."
        else: reply=HELP
    c.execute("INSERT INTO events(id,reply) VALUES(?,?)",(event,reply))
    return reply,False

def extract(data):
    u=data.get("update") or data
    m=u.get("new_message") or u.get("message") or {}
    chat=u.get("chat_id") or m.get("chat_id")
    uid=m.get("sender_id") or u.get("sender_id")
    if not uid and isinstance(chat,str) and chat.startswith("u"): uid=chat
    mid=m.get("message_id")
    text=m.get("text") or ""
    if not all((chat,uid,mid,text)): return None
    return str(chat),str(uid),str(chat)+":"+str(mid),text
