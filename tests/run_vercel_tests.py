"""ทดสอบตัวเชื่อม Vercel (api/): รัน  python3 tests/run_vercel_tests.py  (ควรขึ้น 'ผ่านทั้งหมด')

รัน handler ของ api/index.py, api/samples.py, api/run.py บนเซิร์ฟเวอร์ในเครื่อง (พอร์ตที่ระบบเลือก)
จำลองที่ Vercel เรียกใช้ แล้วเทียบผลกับ src/web.py เดิม ส่ง Host เป็นโดเมนที่ไม่ใช่ localhost
"""
import http.client
import importlib.util
import json
import os
import sys
import threading
from http.server import HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "api"))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, ROOT)

import web  # noqa: E402

HOST = "css113-demo.vercel.app"


def load_handler(name):
    spec = importlib.util.spec_from_file_location("api_" + name, os.path.join(ROOT, "api", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.handler


class Fn:
    """หนึ่งไฟล์ฟังก์ชัน = หนึ่งเซิร์ฟเวอร์ (เหมือน Vercel ที่แยกฟังก์ชันต่อไฟล์)"""
    def __init__(self, name):
        self.server = HTTPServer(("127.0.0.1", 0), load_handler(name))
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def call(self, method, path, body=None, headers=None):
        h = {"Host": HOST}
        h.update(headers or {})
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        data = None
        if body is not None:
            data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
            h.setdefault("Content-Type", "application/json")
            h["Content-Length"] = str(len(data))
        for k, v in h.items():
            c.putheader(k, v)
        c.endheaders(data)
        r = c.getresponse()
        raw = r.read()
        c.close()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, raw

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def read_text(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8-sig") as f:
        return f.read()


def run_body(algo, text, **kw):
    b = {"algorithm": algo, "graph_text": text}
    b.update(kw)
    return b


def t_index(F):
    s, h, raw = F["index"].call("GET", "/")
    with open(os.path.join(ROOT, "web", "index.html"), "rb") as f:
        same = raw == f.read()
    ok = (s == 200 and h["content-type"].startswith("text/html") and same
          and "CSS113-Graph Algorithm Powered" in raw.decode("utf-8")
          and "default-src 'none'" in h.get("content-security-policy", ""))
    # เส้นทางตัดสินจากไฟล์ฟังก์ชัน: แม้ Vercel ส่งพาธหลัง rewrite มาก็ต้องได้หน้าเดิม
    s2, _, raw2 = F["index"].call("GET", "/api/index")
    return "GET / -> %d %d ไบต์ เหมือน web/index.html=%s; /api/index -> %d" % (s, len(raw), same, s2), ok and s2 == 200 and raw2 == raw


def t_samples(F):
    s, h, raw = F["samples"].call("GET", "/api/samples")
    got = json.loads(raw.decode("utf-8"))["samples"]
    want = web.list_samples(web.MAX_BODY)
    names = [x["name"] for x in got]
    ok = (s == 200 and got == want and len(got) == 20 and "pres07_disconnected.txt" in names
          and "test1.txt" in names and h["content-type"].startswith("application/json"))
    return "200, %d ตัวอย่าง เหมือน web.list_samples, มี pres01-08=%s" % (
        len(got), all("pres0%d" % i in " ".join(names) for i in range(1, 9))), ok


def t_run_known(F):
    t1 = read_text("tests/test1.txt")
    problems = []
    for algo, kw, check in (
        ("dijkstra", {"start": 0, "end": 4}, lambda r: r["steps"][-1]["result"] == {"path": [0, 1, 2, 4], "total": 6}),
        ("prim", {"start": 0}, lambda r: r["steps"][-1]["result"]["total"] == 8),
        ("kruskal", {}, lambda r: r["steps"][-1]["result"]["total"] == 8),
        ("dfs", {"start": 0}, lambda r: r["steps"][-1]["result"]["order"] == [0, 1, 2, 4, 3]),
        ("bfs", {"start": 0}, lambda r: r["steps"][-1]["result"]["order"] == [0, 1, 2, 3, 4]),
    ):
        s, _, raw = F["run"].call("POST", "/api/run", run_body(algo, t1, **kw))
        body = json.loads(raw.decode("utf-8"))
        direct = web.run_request(run_body(algo, t1, **kw), web.DEFAULT_CFG)
        if s != 200 or not check(body) or body != json.loads(json.dumps(direct)):
            problems.append("%s status=%d" % (algo, s))
    return "test1: Dijkstra 0->4 = 0,1,2,4 (6), MST 8, DFS/BFS ตรงและเหมือน web.run_request: ปัญหา %d %s" % (
        len(problems), problems), not problems


def t_run_all_samples(F):
    problems = []
    for smp in web.list_samples(web.MAX_BODY):
        for algo in web.ALGORITHMS:
            kw = {}
            if algo in web.NEEDS_START:
                kw["start"] = 0
            if algo == "dijkstra":
                kw["end"] = 0
            body = run_body(algo, smp["text"], **kw)
            s, _, raw = F["run"].call("POST", "/api/run", body)
            try:
                direct = web.run_request(body, web.DEFAULT_CFG)
                want = (200, json.loads(json.dumps(direct)))
            except web.ApiError as e:
                want = (e.status, None)
            got = json.loads(raw.decode("utf-8"))
            if s != want[0] or (want[1] is not None and got != want[1]):
                problems.append("%s/%s %d" % (smp["name"], algo, s))
    return "ทุก sample x 5 อัลกอริทึม ผ่าน adapter = web.run_request (รวมไฟล์ข้อมูลผิด): ปัญหา %d %s" % (
        len(problems), problems[:3]), not problems


def t_errors(F):
    problems = []
    r = F["run"]
    s, _, raw = r.call("POST", "/api/run", run_body("dfs", "2 1\n0 5 1\n", start=0))
    if s != 400 or json.loads(raw)["code"] != "invalid_graph":
        problems.append("graph ผิด %d" % s)
    s, _, raw = r.call("POST", "/api/run", run_body("dfs", "2 1\n0 1 1\n", start=9))
    if s != 400 or json.loads(raw)["code"] != "invalid_vertex":
        problems.append("start ผิด %d" % s)
    s, _, raw = r.call("POST", "/api/run", {"algorithm": "x", "graph_text": "1 0\n"})
    if s != 400:
        problems.append("algorithm ผิด %d" % s)
    s, h, _ = r.call("GET", "/api/run")
    if s != 405 or h.get("allow") != "POST":
        problems.append("GET run -> %d" % s)
    s, h, _ = F["samples"].call("POST", "/api/samples", {})
    if s != 405 or h.get("allow") != "GET":
        problems.append("POST samples -> %d" % s)
    s, _, _ = r.call("POST", "/api/run", b"{}", {"Content-Type": "text/plain"})
    if s != 415:
        problems.append("content-type -> %d" % s)
    s, _, _ = r.call("POST", "/api/run", b"x" * (web.MAX_BODY + 1))
    if s != 413:
        problems.append("body ใหญ่ -> %d" % s)
    ok_body = run_body("kruskal", "1 0\n")
    s, _, _ = r.call("POST", "/api/run", ok_body, {"Origin": "https://" + HOST})
    if s != 200:
        problems.append("Origin เดียวกัน -> %d" % s)
    for bad in ("https://evil.example", "http://127.0.0.1:8000", "null"):
        s, _, raw = r.call("POST", "/api/run", ok_body, {"Origin": bad})
        if s != 403 or json.loads(raw)["code"] != "bad_origin":
            problems.append("Origin %s -> %d" % (bad, s))
    return "400/405/413/415 และ Origin ต่างโดเมน -> 403 (เหมือนกติกาเดิม): ปัญหา %d %s" % (len(problems), problems), not problems


def main():
    F = {n: Fn(n) for n in ("index", "samples", "run")}
    cases = [("V1", "GET /", t_index), ("V2", "GET /api/samples", t_samples),
             ("V3", "POST /api/run (test1)", t_run_known), ("V4", "POST /api/run ทุก sample", t_run_all_samples),
             ("V5", "ข้อผิดพลาด/Origin", t_errors)]
    failed = 0
    try:
        for cid, label, fn in cases:
            try:
                actual, ok = fn(F)
            except Exception as e:
                import traceback
                traceback.print_exc()
                actual, ok = "ข้อยกเว้น %r" % e, False
            failed += not ok
            print("[%s] %-4s %-26s %s" % ("ผ่าน" if ok else "ไม่ผ่าน", cid, label, actual))
    finally:
        for f in F.values():
            f.close()
    print("\n" + ("ผ่านทั้งหมด %d กรณี" % len(cases) if not failed else "ไม่ผ่าน %d กรณี" % failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
