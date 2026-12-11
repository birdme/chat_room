import subprocess, sys, time, requests, json, os, signal

# Manual integration script, not a pytest case
__test__ = False
os.environ["DATABASE_URL"] = "sqlite:///./data/test.db"
from app.database import engine, Base
import os; os.remove('data/test.db') if os.path.exists('data/test.db') else None
Base.metadata.create_all(bind=engine)

proc = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "app:create_app", "--factory",
     "--host", "127.0.0.1", "--port", "8766", "--log-level", "error"],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
)
print("PID=%d" % proc.pid, flush=True)

for i in range(30):
    time.sleep(0.5)
    try:
        r = requests.get("http://127.0.0.1:8766/api/health", timeout=1)
        if r.status_code == 200:
            print("OK", flush=True)
            break
    except requests.exceptions.ConnectionError:
        if i == 0:
            print("waiting...", flush=True)
else:
    print("TIMEOUT: uvicorn did not start", flush=True)
    proc.terminate()
    sys.exit(1)

base_url = "http://127.0.0.1:8766"
results = []
def test(name, method, url, success_codes=None, **kw):
    r = method(url, **kw)
    results.append((name, r.status_code, success_codes))
    try: data = r.json()
    except: data = {}
    print("[%d] %s: %d  %s" % (len(results), name, r.status_code, json.dumps(data, ensure_ascii=False)[:120]), flush=True)
    return r, data

# 1 health
test("health", requests.get, base_url + "/api/health")

# 2 register
test("register", requests.post, base_url + "/api/auth/register",
     json={"username":"alice@test.com","nickname":"Alice","email":"alice@test.com","password":"Alice123!"})

# 3 login
r, data = test("login", requests.post, base_url + "/api/auth/login",
     json={"email":"alice@test.com","password":"Alice123!"})
token = data.get("access_token","")
headers = {"Authorization": "Bearer "+token}

if token:
    # 4 me
    test("me", requests.get, base_url + "/api/auth/me", headers=headers)
    # 5 create room
    r, data = test("create_room", requests.post, base_url + "/api/rooms",
         json={"name":"general","description":"test"}, headers=headers)
    room_id = data.get("id")
    if room_id:
        test("rooms", requests.get, base_url + "/api/rooms", headers=headers)
        test("send_msg", requests.post, base_url + "/api/messages",
             json={"room_id":room_id,"content":"Hello World","msg_type":"text"}, headers=headers)
        test("history", requests.get, base_url + "/api/messages/room/%d" % room_id, headers=headers)
        test("members", requests.get, base_url + "/api/rooms/%d/members" % room_id, headers=headers)
        test("search", requests.get, base_url + "/api/messages/search?q=Hello&room_id=%d" % room_id, headers=headers)
    test("users", requests.get, base_url + "/api/sessions/active", headers=headers)
    test("private_msgs", requests.get, base_url + "/api/messages/private/999",
         success_codes={200, 404}, headers=headers)

proc.terminate()
proc.wait(timeout=5)

ok = sum(1 for name, c, success_codes in results if c in (success_codes or range(0, 400)))
t = len(results)
print("")
print("=== RESULT: %s  %d/%d" % ("ALL PASS" if ok==t else "SOME FAIL", ok, t))
for name, code, success_codes in results:
    print("  %s %s -> %d" % ("PASS" if code in (success_codes or range(0, 400)) else "FAIL", name, code))
if ok == t:
    print("SUCCESS: All APIs working!")
else:
    sys.exit(1)
