# অচেনা মানুষের সাথে লেখা চ্যাট। চালাতে: python chat.py
import json, os, secrets, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("PORT", 8000))
lock = threading.Lock()
users = {}      # id -> তথ্য
reports = {}    # ip -> {যারা রিপোর্ট করেছে তাদের ip: সময়}

def banned(ip):
    r = reports.get(ip, {})
    return sum(time.time() - t < 86400 for t in r.values()) >= 3

def leave(uid, note="অন্যজন চলে গেছে"):
    p = users[uid].pop("partner", None)
    if p in users:
        users[p].pop("partner", None)
        users[p].update(waiting=False, inbox=[["sys", note + "। 'পরের জন' চাপো"]])

def match(uid):
    me = users[uid]
    for oid, o in users.items():
        if oid != uid and o["waiting"] and oid not in me["blocked"] and uid not in o["blocked"]:
            me.update(partner=oid, waiting=False)
            o.update(partner=uid, waiting=False)
            for u in (me, o):
                u["inbox"].append(["sys", "একজনকে পাওয়া গেছে, হাই বলো"])
            return

def act(q, ip):
    now = time.time()
    for k in [k for k, u in users.items() if now - u["seen"] > 30]:
        leave(k)
        del users[k]
    if banned(ip):
        return dict(state="banned", inbox=[])
    a, uid = q.get("a"), q.get("id")
    if uid not in users:
        uid = secrets.token_urlsafe(12)
        users[uid] = dict(seen=now, waiting=False, inbox=[], blocked=set(), ip=ip, last=0)
    me = users[uid]
    me["seen"] = now
    if a == "next":
        p = me.get("partner")
        if p:  # একই জনের সাথে সাথে সাথে আবার জুড়বে না
            me["blocked"].add(p)
        leave(uid)
        me.update(waiting=True, inbox=[])
    elif a == "stop":
        leave(uid)
        me.update(waiting=False, inbox=[["sys", "চ্যাট বন্ধ"]])
    elif a == "report" and me.get("partner"):
        p = me["partner"]
        reports.setdefault(users[p]["ip"], {})[ip] = now
        me["blocked"].add(p)
        leave(uid, "চ্যাট শেষ হয়েছে")
        me.update(waiting=True, inbox=[["sys", "রিপোর্ট করা হয়েছে"]])
    elif a == "say" and me.get("partner"):
        text = str(q.get("text", "")).strip()[:500]
        if text and now - me["last"] > 0.5:
            me["last"] = now
            me["inbox"].append(["me", text])
            users[me["partner"]]["inbox"].append(["them", text])
    if me["waiting"]:
        match(uid)
    out, me["inbox"] = me["inbox"], []
    state = "chat" if me.get("partner") else "wait" if me["waiting"] else "idle"
    online = sum(now - u["seen"] < 10 for u in users.values())
    return dict(id=uid, state=state, inbox=out, online=online)

PAGE = """<!doctype html><html lang="bn"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>অচেনা আড্ডা</title>
<style>
body{font-family:sans-serif;margin:0;height:100dvh;display:flex;flex-direction:column;background:#1d2233;color:#fff}
[hidden]{display:none!important}
header,#bar,form{padding:8px;display:flex;gap:6px;align-items:center;justify-content:center}
#log{flex:1;overflow:auto;padding:8px;display:flex;flex-direction:column;gap:6px}
.me,.them{padding:8px 12px;border-radius:14px;max-width:80%;overflow-wrap:anywhere}
.me{align-self:flex-end;background:#1e73e8}.them{align-self:flex-start;background:#3a4160}
.sys{align-self:center;color:#aab;font-size:14px}
button,input{font-size:16px;padding:10px 14px;border:0;border-radius:8px}
button{background:#ffd54a;color:#111}input{flex:1;min-width:0}
#gate{margin:auto;padding:20px;text-align:center;line-height:1.6}
</style>
<div id="gate"><h2>অচেনা আড্ডা</h2>
<p>শুধু ১৮ বছর বা তার বেশি বয়সীদের জন্য।<br>নাম, ফোন নম্বর, ঠিকানা, ছবি বা OTP কাউকে দিও না।<br>টাকা চাইলে বা বাজে কথা বললে রিপোর্ট করো।</p>
<button onclick="go()">আমার বয়স ১৮+, শুরু করি</button></div>
<header id="head" hidden></header><div id="log" hidden></div>
<div id="bar" hidden><button onclick="send('next')">পরের জন</button><button onclick="send('stop')">বন্ধ</button><button onclick="confirm('রিপোর্ট করবে?')&&send('report')">রিপোর্ট</button></div>
<form id="form" hidden><input id="text" maxlength="500" placeholder="কিছু লেখো..." autocomplete="off"><button>পাঠাও</button></form>
<script>
const $=i=>document.getElementById(i);let id='',chain=Promise.resolve();
function add(k,t){const d=document.createElement('div');d.className=k;d.textContent=t;$('log').append(d);$('log').scrollTop=1e9}
async function call(a,text){try{const r=await(await fetch('/api',{method:'POST',body:JSON.stringify({a,id,text})})).json();
 if(a=='next')$('log').replaceChildren();
 id=r.id||id;r.inbox.forEach(m=>add(...m));
 $('head').textContent=r.state=='banned'?'অনেক রিপোর্টের কারণে তুমি ২৪ ঘণ্টার জন্য বন্ধ':(r.state=='chat'?'কথা চলছে':r.state=='wait'?'কাউকে খোঁজা হচ্ছে...':'থামানো আছে')+' | অনলাইনে '+r.online+' জন'}
 catch(e){$('head').textContent='সংযোগ নেই'}}
function send(a,text){chain=chain.then(()=>call(a,text))}
function go(){$('gate').hidden=true;for(const i of['head','log','bar','form'])$(i).hidden=false;send('next');setInterval(()=>send('poll'),1500)}
$('form').onsubmit=e=>{e.preventDefault();const t=$('text').value.trim();if(t)send('say',t);$('text').value=''};
</script></html>"""

class Handler(BaseHTTPRequestHandler):
    def reply(self, body, kind):
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.reply(PAGE, "text/html")

    def do_POST(self):
        try:
            q = json.loads(self.rfile.read(min(int(self.headers["Content-Length"]), 4000)))
            ip = self.headers.get("X-Forwarded-For", self.client_address[0]).split(",")[0].strip()
            with lock:
                out = act(q, ip)
        except (ValueError, TypeError, AttributeError):
            return self.send_error(400)
        self.reply(json.dumps(out), "application/json")

    def log_message(self, *args):
        pass

if __name__ == "__main__":
    print(f"চালু: http://localhost:{PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
