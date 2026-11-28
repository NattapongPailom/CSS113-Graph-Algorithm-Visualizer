"""ชุดทดสอบ backend ของหน้าเว็บ: รัน  python3 tests/run_web_tests.py  (ควรขึ้น 'ผ่านทั้งหมด')

เริ่มเซิร์ฟเวอร์จริงบน 127.0.0.1 พอร์ตที่ระบบเลือก (เธรดเบื้องหลัง) แล้วยิงคำขอผ่าน socket
"""
import contextlib
import glob
import io
import json
import os
import random
import re
import shutil
import subprocess
import socket
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

import web
from input_loader import GraphError, load_graph

ALL_RESPONSES = []   # (วิธี, พาธ, สถานะ, header) ของทุกคำตอบ ใช้ตรวจ Access-Control-*
ALGOS = ("dfs", "bfs", "dijkstra", "prim", "kruskal")


# ---------- ตัวช่วย ----------
class Running:
    """เซิร์ฟเวอร์ทดสอบบนเธรดเบื้องหลัง"""
    def __init__(self, **kw):
        self.server = web.make_server(0, **kw)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(5)


def read_response(sock):
    buf = b""
    while True:
        chunk = sock.recv(65536)
        if not chunk:
            break
        buf += chunk
    head, _, body = buf.partition(b"\r\n\r\n")
    lines = head.decode("iso-8859-1").split("\r\n")
    status = int(lines[0].split()[1])
    headers = {}
    for ln in lines[1:]:
        k, _, v = ln.partition(":")
        headers[k.strip().lower()] = v.strip()
    return status, headers, body


def send_raw(port, data, timeout=5, record=("?", "?")):
    with socket.create_connection(("127.0.0.1", port), timeout=timeout) as s:
        s.sendall(data)
        status, headers, body = read_response(s)
    ALL_RESPONSES.append((record[0], record[1], status, headers))
    return status, headers, body


def req(port, method, path, headers=None, body=None, host="default", timeout=5):
    h = {}
    if host == "default":
        host = "127.0.0.1:%d" % port
    if host is not None:
        h["Host"] = host
    h.update(headers or {})
    if body is not None and "Content-Length" not in h:
        h["Content-Length"] = str(len(body))
    h = {k: v for k, v in h.items() if v is not None}
    head = "%s %s HTTP/1.1\r\n" % (method, path) + "".join("%s: %s\r\n" % kv for kv in h.items()) + "\r\n"
    return send_raw(port, head.encode("utf-8") + (body or b""), timeout, (method, path))


def post_run(port, obj, **kw):
    body = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    headers.update(kw.pop("headers", {}))
    return req(port, "POST", "/api/run", headers=headers, body=body, **kw)


def strict_json(body):
    def refuse(c):
        raise ValueError(c)
    return json.loads(body.decode("utf-8"), parse_constant=refuse)


def jsonbody(resp):
    return strict_json(resp[2])


def is_thai(text):
    return any("฀" <= c <= "๿" for c in text)


def sample_text(name):
    for d in (os.path.join(ROOT, "tests"), os.path.join(ROOT, "web", "samples"),
              os.path.join(ROOT, "web", "samples", "presentation")):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            with open(p, encoding="utf-8-sig") as f:
                return f.read()
    raise FileNotFoundError(name)


def run(port, name, algo, start=0, end=None):
    obj = {"graph_text": sample_text(name), "algorithm": algo}
    if algo in ("dfs", "bfs", "dijkstra", "prim"):
        obj["start"] = start
    if algo == "dijkstra":
        obj["end"] = end
    return post_run(port, obj)


def verdict(problems, label):
    return "%s: ปัญหา %d %s" % (label, len(problems), problems[:3]), not problems


# ---------- กรณีทดสอบ ----------
def t_bind(S):
    problems = []
    if S.server.server_address[0] != "127.0.0.1":
        problems.append("bind %r" % (S.server.server_address,))
    import argparse
    parser = web.build_parser()
    if parser.parse_args([]).port != 8000 or parser.parse_args(["--port", "9"]).port != 9:
        problems.append("--port")
    for bad in (["--host", "0.0.0.0"], ["--host=127.0.0.1"]):
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                parser.parse_args(bad)
            problems.append("--host ถูกรับ")
        except SystemExit as e:
            if e.code == 0:
                problems.append("--host exit 0")
    return verdict(problems, "ผูก 127.0.0.1, มี --port, ไม่มี --host")


def t_samples(S):
    problems = []
    st, h, _ = resp = req(S.port, "GET", "/api/samples")
    data = jsonbody(resp)
    names = [x["name"] for x in data["samples"]]
    expected = sorted({os.path.basename(p) for p in
                       glob.glob(os.path.join(ROOT, "tests", "test*.txt")) +
                       glob.glob(os.path.join(ROOT, "web", "samples", "*.txt")) +
                       glob.glob(os.path.join(ROOT, "web", "samples", "presentation", "*.txt"))})
    if st != 200 or "application/json" not in h.get("content-type", ""):
        problems.append("สถานะ/ชนิด")
    if sorted(names) != expected:
        problems.append("ไม่ตรง whitelist %s" % sorted(set(names) ^ set(expected)))
    groups = {x["name"]: x.get("group") for x in data["samples"]}
    pres = sorted(n for n, g in groups.items() if g == "presentation")
    if len(pres) < 8 or any(not n.startswith("pres") for n in pres):
        problems.append("กลุ่ม presentation ไม่ถูกต้อง %s" % pres)
    if any(g == "original" for n, g in groups.items() if n.startswith("pres")) or \
            any(g != "original" for n, g in groups.items() if not n.startswith("pres")):
        problems.append("ข้อมูลเดิมกับข้อมูลนำเสนอปนกัน")
    if names != [n for n in names if groups[n] == "original"] + [n for n in names if groups[n] == "presentation"]:
        problems.append("ข้อมูลเดิมต้องมาก่อน")
    for need in ("test1.txt", "test4.txt", "kruskal_cycle.txt", "test8_bad_range.txt",
                 "test9_bad_count.txt", "test10_bad_negative.txt", "test11_bad_number.txt"):
        if need not in names:
            problems.append("ขาด " + need)
    if any("/" in n or "\\" in n or ".." in n for n in names):
        problems.append("ชื่อมีตัวคั่นพาธ")
    if "run_tests.py" in names or any(not n.endswith(".txt") for n in names):
        problems.append("มีไฟล์นอก whitelist")
    t = {x["name"]: x["text"] for x in data["samples"]}
    if t.get("test1.txt") != sample_text("test1.txt"):
        problems.append("เนื้อหา test1")
    return verdict(problems, "GET /api/samples ตรง whitelist %d ไฟล์" % len(names))


def t_paths(S):
    problems = []
    for p in ("/../src/main.py", "/src/main.py", "/%2e%2e/", "/%2e%2e/src/main.py", "/web/index.html",
              "/web/samples/kruskal_cycle.txt", "//etc/passwd", "/api/samples/../run", "/api/",
              "/tests/test1.txt", "/api/samples/", "/index.html", "/..%2fsrc%2fmain.py"):
        resp = req(S.port, "GET", p)
        try:
            b = jsonbody(resp)
        except ValueError:
            b = {}
        if resp[0] != 404 or b.get("code") != "not_found" or not is_thai(b.get("error", "")):
            problems.append("%s -> %d" % (p, resp[0]))
    return verdict(problems, "พาธนอกเส้นทาง/path traversal -> 404 JSON")


def t_index(S):
    resp = req(S.port, "GET", "/")
    index = os.path.join(ROOT, "web", "index.html")
    problems = []
    if os.path.isfile(index):
        if resp[0] != 200 or not resp[1].get("content-type", "").startswith("text/html"):
            problems.append("มี index.html แต่ตอบ %d" % resp[0])
        label = "GET / ส่ง index.html (200 text/html)"
    else:
        b = jsonbody(resp)
        if resp[0] != 404 or b.get("code") != "not_found" or not is_thai(b["error"]):
            problems.append("ไม่มี index.html ต้อง 404 JSON ได้ %d" % resp[0])
        label = "GET / ตอบ 404 JSON (ยังไม่มี web/index.html)"
    return verdict(problems, label)


def t_methods(S):
    problems = []
    cases = [("/", "GET"), ("/api/samples", "GET"), ("/api/run", "POST")]
    for path, allowed in cases:
        for m in ("GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"):
            if m == allowed:
                continue
            resp = req(S.port, m, path, headers={"Content-Type": "application/json"},
                       body=b"{}" if m in ("POST", "PUT", "PATCH") else None)
            if resp[0] != 405 or resp[1].get("allow") != allowed:
                problems.append("%s %s -> %d allow=%s" % (m, path, resp[0], resp[1].get("allow")))
            elif m != "HEAD":
                b = jsonbody(resp)
                if b.get("code") != "method_not_allowed" or not is_thai(b["error"]):
                    problems.append("รูปแบบ error %s %s" % (m, path))
    return verdict(problems, "วิธีไม่ถูก (รวม OPTIONS/HEAD) -> 405 + Allow")


def t_host_origin(S):
    problems = []
    for method, path, body in (("GET", "/api/samples", None), ("POST", "/api/run", b"{}"),
                               ("GET", "/nope", None), ("OPTIONS", "/api/run", None), ("GET", "/", None)):
        for host in ("evil.example", "evil.example:%d" % S.port, "127.0.0.1:1", "127.0.0.1.evil.com:%d" % S.port, ""):
            r = req(S.port, method, path, host=host, body=body, headers={"Content-Type": "application/json"})
            if r[0] != 403 or jsonbody(r).get("code") != "bad_host":
                problems.append("Host %r %s %s -> %d" % (host, method, path, r[0]))
    r = send_raw(S.port, b"GET /api/samples HTTP/1.0\r\n\r\n")
    if r[0] != 403:
        problems.append("ไม่มี Host -> %d" % r[0])
    for host in ("127.0.0.1:%d" % S.port, "localhost:%d" % S.port):
        if req(S.port, "GET", "/api/samples", host=host)[0] != 200:
            problems.append("Host ที่ถูกถูกปฏิเสธ " + host)
    for origin in ("http://evil.example", "null", "https://127.0.0.1:%d" % S.port, "http://127.0.0.1",
                   "http://evil.example:%d" % S.port):
        r = req(S.port, "GET", "/api/samples", headers={"Origin": origin})
        r2 = post_run(S.port, {}, headers={"Origin": origin})
        if r[0] != 403 or jsonbody(r).get("code") != "bad_origin" or r2[0] != 403:
            problems.append("Origin %r -> %d/%d" % (origin, r[0], r2[0]))
    for origin in ("http://127.0.0.1:%d" % S.port, "http://localhost:%d" % S.port):
        if req(S.port, "GET", "/api/samples", headers={"Origin": origin})[0] != 200:
            problems.append("Origin ที่ถูกถูกปฏิเสธ " + origin)
        if post_run(S.port, {"graph_text": sample_text("test1.txt"), "algorithm": "kruskal"},
                    headers={"Origin": origin})[0] != 200:
            problems.append("POST Origin ที่ถูกถูกปฏิเสธ " + origin)
    return verdict(problems, "ตรวจ Host/Origin (spoof -> 403, ถูกต้อง -> ผ่าน)")


def t_post_headers(S):
    problems = []
    body = b"{}"
    for ct in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data; boundary=x",
               "application/jsonx", "text/json", "application/json; charset=latin-1", None):
        r = req(S.port, "POST", "/api/run", headers={"Content-Type": ct}, body=body)
        if r[0] != 415 or jsonbody(r).get("code") != "unsupported_media_type":
            problems.append("Content-Type %r -> %d" % (ct, r[0]))
    good = {"graph_text": "1 0", "algorithm": "kruskal"}
    for ct in ("application/json", "application/json; charset=utf-8", "Application/JSON"):
        if post_run(S.port, good, headers={"Content-Type": ct})[0] != 200:
            problems.append("Content-Type ที่ถูกถูกปฏิเสธ " + ct)
    r = send_raw(S.port, ("POST /api/run HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nContent-Type: application/json\r\n\r\n"
                          % S.port).encode())
    if r[0] != 411 or jsonbody(r).get("code") != "length_required":
        problems.append("ไม่มี Content-Length -> %d" % r[0])
    for bad in ("abc", "-5", "1.5"):
        r = post_run(S.port, b"{}", headers={"Content-Length": bad})
        if r[0] != 400 or not is_thai(jsonbody(r)["error"]):
            problems.append("Content-Length %r -> %d" % (bad, r[0]))
    return verdict(problems, "Content-Type -> 415, Content-Length ขาด -> 411, ผิดรูป -> 400")


def t_too_large(S):
    problems = []
    t0 = time.perf_counter()
    r = req(S.port, "POST", "/api/run", headers={"Content-Type": "application/json",
                                                "Content-Length": str(10 ** 9)}, timeout=3)
    dt = time.perf_counter() - t0
    if r[0] != 413 or jsonbody(r).get("code") != "too_large" or dt > 2:
        problems.append("claim 1e9 -> %d ใช้ %.2fs" % (r[0], dt))
    big = json.dumps({"graph_text": "1 0\n" + "# x\n" * 6000, "algorithm": "kruskal"}).encode()
    r = post_run(S.port, big)
    if len(big) <= web.MAX_BODY or r[0] != 413:
        problems.append("body จริงเกิน -> %d" % r[0])
    edge = web.MAX_BODY
    pad = edge - len(json.dumps({"graph_text": "", "algorithm": "kruskal"}))
    ok_body = json.dumps({"graph_text": "# " + "a" * (pad - 2), "algorithm": "kruskal"}).encode()
    if len(ok_body) != edge:
        problems.append("เตรียม body พอดีขีดจำกัดไม่ได้")
    elif post_run(S.port, ok_body)[0] == 413:
        problems.append("body พอดีขีดจำกัดถูกปฏิเสธ")
    return verdict(problems, "body ใหญ่เกิน -> 413 ทันที (ไม่รอ body)")


def t_bad_requests(S):
    problems = []
    g = sample_text("test1.txt")
    cases = [
        ("json เสีย", b"{bad"), ("ว่าง", b""), ("array", b"[1]"), ("string", b'"x"'), ("null", b"null"), ("เลข", b"5"),
        ("utf8 เสีย", b'{"graph_text": "\xff\xfe"}'),
        ("ไม่มี graph_text", {"algorithm": "kruskal"}),
        ("graph_text ไม่ใช่ str", {"graph_text": 5, "algorithm": "kruskal"}),
        ("ไม่มี algorithm", {"graph_text": g}),
        ("algorithm แปลก", {"graph_text": g, "algorithm": "astar"}),
        ("algorithm ไม่ใช่ str", {"graph_text": g, "algorithm": ["dfs"]}),
        ("ไม่มี start", {"graph_text": g, "algorithm": "dfs"}),
        ("start bool", {"graph_text": g, "algorithm": "dfs", "start": True}),
        ("start float", {"graph_text": g, "algorithm": "bfs", "start": 1.0}),
        ("start str", {"graph_text": g, "algorithm": "prim", "start": "0"}),
        ("start null", {"graph_text": g, "algorithm": "prim", "start": None}),
        ("start เกินช่วง", {"graph_text": g, "algorithm": "dfs", "start": 5}),
        ("start ติดลบ", {"graph_text": g, "algorithm": "dfs", "start": -1}),
        ("dijkstra ไม่มี end", {"graph_text": g, "algorithm": "dijkstra", "start": 0}),
        ("end bool", {"graph_text": g, "algorithm": "dijkstra", "start": 0, "end": False}),
        ("end float", {"graph_text": g, "algorithm": "dijkstra", "start": 0, "end": 2.5}),
        ("end เกินช่วง", {"graph_text": g, "algorithm": "dijkstra", "start": 0, "end": 99}),
        ("กราฟผิด", {"graph_text": "abc", "algorithm": "kruskal"}),
        ("กราฟว่าง", {"graph_text": "", "algorithm": "kruskal"}),
    ]
    for label, obj in cases:
        r = post_run(S.port, obj)
        try:
            b = jsonbody(r)
        except ValueError:
            problems.append(label + ": ไม่ใช่ JSON")
            continue
        if r[0] != 400 or not is_thai(b.get("error", "")) or not b.get("code"):
            problems.append("%s -> %d %s" % (label, r[0], b))
    r = post_run(S.port, {"graph_text": g, "algorithm": "dfs", "start": 5})
    if jsonbody(r)["error"] != "จุดยอด 5 อยู่นอกช่วง 0..4" or jsonbody(r)["code"] != "invalid_vertex":
        problems.append("ข้อความจุดยอดไม่ตรง CLI")
    # key เกินที่ไม่ใช้ต้องไม่ทำให้พัง และ kruskal ไม่ต้องมี start
    if post_run(S.port, {"graph_text": g, "algorithm": "kruskal", "foo": 1})[0] != 200:
        problems.append("kruskal ไม่ต้องมี start")
    return verdict(problems, "คำขอผิด %d แบบ -> 400 ข้อความไทย" % len(cases))


def t_algorithms(S):
    problems = []
    want = {
        "dfs": lambda d: d["order"] == [0, 1, 2, 4, 3],
        "bfs": lambda d: d["order"] == [0, 1, 2, 3, 4],
        "dijkstra": lambda d: d["path"] == [0, 1, 2, 4] and d["total"] == 6,
        "prim": lambda d: d["total"] == 8,
        "kruskal": lambda d: d["total"] == 8,
    }
    for a in ALGOS:
        r = run(S.port, "test1.txt", a, 0, 4)
        b = jsonbody(r)
        steps = b.get("steps", [])
        if r[0] != 200 or b["algo"] != a or b["n"] != 5:
            problems.append(a + ": สถานะ/ฟิลด์")
        if [s["step"] for s in steps] != list(range(len(steps))):
            problems.append(a + ": step ไม่เรียง")
        if not steps or steps[0]["type"] != "init" or steps[-1]["type"] != "done":
            problems.append(a + ": init/done")
        elif not want[a](steps[-1]["result"]):
            problems.append("%s: คำตอบ %s" % (a, steps[-1]["result"]))
        exp_params = {} if a == "kruskal" else ({"start": 0, "end": 4} if a == "dijkstra" else {"start": 0})
        if b["params"] != exp_params:
            problems.append("%s: params %s" % (a, b["params"]))
        if b["warnings"] != [] or b["edges"] != [list(e) for e in load_graph(os.path.join(HERE, "test1.txt"))[2]]:
            problems.append(a + ": edges/warnings")
    return verdict(problems, "5 อัลกอริทึมบน test1 ตรงคำตอบใน README")


def t_all_samples(S):
    problems = []
    names = [x["name"] for x in jsonbody(req(S.port, "GET", "/api/samples"))["samples"]]
    ok_n = bad_n = 0
    for name in names:
        path = os.path.join(ROOT, "tests", name)
        if not os.path.isfile(path):
            path = os.path.join(ROOT, "web", "samples", name)
        if not os.path.isfile(path):
            path = os.path.join(ROOT, "web", "samples", "presentation", name)
        try:
            load_graph(path, [])
            expect = None
        except GraphError as e:
            expect = str(e)
        r = run(S.port, name, "dfs", 0)
        b = jsonbody(r)
        if expect is None:
            ok_n += 1
            if r[0] != 200 or b["steps"][-1]["type"] != "done":
                problems.append("%s -> %d" % (name, r[0]))
        else:
            bad_n += 1
            if "bad_" not in name:
                problems.append("%s ผิดแต่ชื่อไม่มี bad_" % name)
            if r[0] != 400 or b["error"] != expect or b["code"] != "invalid_graph":
                problems.append("%s: %d %r != %r" % (name, r[0], b.get("error"), expect))
    if bad_n < 4:
        problems.append("พบไฟล์ bad_ น้อยเกินไป")
    b = jsonbody(run(S.port, "test5.txt", "kruskal"))
    w = []
    load_graph(os.path.join(HERE, "test5.txt"), w)
    if b["warnings"] != w or len(w) != 2:
        problems.append("warnings test5 %s" % b["warnings"])
    return verdict(problems, "ทุกไฟล์ตัวอย่าง (ถูก %d / ผิด %d) ผลเท่า CLI, warnings test5" % (ok_n, bad_n))


def t_graph_limits(S):
    problems = []
    t0 = time.perf_counter()
    for text in ("31 0", "1000000000 0", "# c\n  31   0  "):
        r = post_run(S.port, {"graph_text": text, "algorithm": "kruskal"})
        b = jsonbody(r)
        if r[0] != 422 or b["code"] != "graph_too_large" or "เกินขีดจำกัด" not in b["error"] \
                or not b["error"].endswith("ให้ใช้ CLI แทน)"):
            problems.append("%r -> %d %s" % (text, r[0], b))
    r = post_run(S.port, {"graph_text": "5 101", "algorithm": "kruskal"})
    if r[0] != 422 or jsonbody(r)["code"] != "graph_too_large" or "M=101" not in jsonbody(r)["error"]:
        problems.append("101 เส้น -> %d" % r[0])
    if time.perf_counter() - t0 > 2:
        problems.append("ช้า")
    r = post_run(S.port, {"graph_text": "30 0", "algorithm": "dfs", "start": 29})
    if r[0] != 200:
        problems.append("N=30 พอดีต้องผ่าน")
    return verdict(problems, "ขีดจำกัดกราฟ (N>30, M>100, 1e9 -> 422 ทันที)")


def t_collector(S):
    problems = []
    events, cb = web.make_collector(5)
    for i in range(5):
        cb({"i": i})
    try:
        cb({"i": 5})
        problems.append("ไม่โยนที่ event ที่ 6")
    except web.TraceLimitExceeded:
        pass
    if len(events) != 5:
        problems.append("เก็บ %d" % len(events))
    # ขีดจำกัดต้องหยุดการสร้างระหว่างทาง: นับจำนวนครั้งที่อัลกอริทึมเรียก callback
    n, adj, edges = load_graph(os.path.join(HERE, "test1.txt"))
    for name, fn in (("dfs", lambda t: web.dfs(adj, 0, trace=t)), ("bfs", lambda t: web.bfs(adj, 0, trace=t)),
                     ("dijkstra", lambda t: web.dijkstra(n, adj, 0, 4, trace=t)),
                     ("prim", lambda t: web.prim(n, adj, 0, trace=t)),
                     ("kruskal", lambda t: web.kruskal(n, edges, trace=t))):
        for limit in (1, 3):
            events, inner = web.make_collector(limit)
            calls = [0]

            def counting(ev):
                calls[0] += 1
                inner(ev)
            try:
                fn(counting)
                problems.append("%s limit %d ไม่โยน" % (name, limit))
            except web.TraceLimitExceeded:
                if calls[0] != limit + 1 or len(events) != limit:
                    problems.append("%s limit %d: เรียก %d เก็บ %d" % (name, limit, calls[0], len(events)))
    return verdict(problems, "collector หยุดที่ limit+1 event ก่อนเก็บ (5 อัลกอริทึม)")


def t_trace_limit_http():
    problems = []
    with Running(trace_limit=5) as S:
        r = run(S.port, "test1.txt", "dfs", 0)
        b = jsonbody(r)
        if r[0] != 422 or b.get("code") != "trace_limit" or b.get("limit") != 5 or "steps" in b \
                or "5 ขั้น" not in b["error"] or not is_thai(b["error"]):
            problems.append("trace_limit=5 -> %d %s" % (r[0], b))
        if post_run(S.port, {"graph_text": "1 0", "algorithm": "kruskal"})[0] != 200:
            problems.append("กราฟเล็กต้องผ่าน (2 event)")
    return verdict(problems, "trace_limit=5 -> 422 trace_limit limit=5 ไม่มี partial")


def t_message_2000():
    # ข้อความต้องใช้ตัวเลขขีดจำกัดจริงของเซิร์ฟเวอร์ พร้อมตัวคั่นหลักพัน
    problems = []
    if (web.TRACE_LIMIT, web.MAX_N, web.MAX_M, web.MAX_BODY) != (2000, 30, 100, 16384):
        problems.append("ค่าคงที่เริ่มต้น")
    # ตรวจรูปแบบตัวเลขของข้อความผ่านฟังก์ชันเดียวกับที่เซิร์ฟเวอร์ใช้ (จำลองอัลกอริทึมที่ผลิต event เกิน)
    msg = []
    for lim in (1500, 2000):
        orig = web.kruskal
        web.kruskal = lambda n, edges, trace=None: [trace({"type": "x"}) for _ in range(lim + 1)]
        try:
            web.run_request({"graph_text": "1 0", "algorithm": "kruskal"},
                            {"trace_limit": lim, "max_n": 30, "max_m": 100})
        except web.ApiError as e:
            msg.append(e.message)
        finally:
            web.kruskal = orig
    if msg != ["ขั้นตอนเกิน 1,500 ขั้น แสดงผลไม่ได้ ให้ใช้ CLI แทน",
               "ขั้นตอนเกิน 2,000 ขั้น แสดงผลไม่ได้ ให้ใช้ CLI แทน"]:
        problems.append("ข้อความ %s" % msg)
    return verdict(problems, "ข้อความขีดจำกัดใช้เลขจริง + ค่าคงที่ 2000/30/100/16384")


def t_largest(S):
    problems = []
    rng = random.Random(30100)
    for trial in range(5):
        n, m = 30, 100
        pairs = {(rng.randrange(i), i) for i in range(1, n)}      # ต้นไม้ขึงให้เชื่อมต่อ
        while len(pairs) < m:
            a, b = rng.sample(range(n), 2)
            pairs.add((min(a, b), max(a, b)))
        lines = ["%d %d" % (n, m)] + ["%d %d %d" % (u, v, rng.randint(0, 9)) for u, v in sorted(pairs)]
        text = "\n".join(lines)
        for a in ALGOS:
            obj = {"graph_text": text, "algorithm": a, "start": rng.randrange(n), "end": rng.randrange(n)}
            if a == "kruskal":
                obj = {"graph_text": text, "algorithm": a}
            r = post_run(S.port, obj)
            if r[0] != 200:
                problems.append("%s trial %d -> %d" % (a, trial, r[0]))
                continue
            k = len(jsonbody(r)["steps"])
            if k > web.TRACE_LIMIT:
                problems.append("%s steps %d" % (a, k))
    return verdict(problems, "กราฟใหญ่สุด N=30 M=100 (5 กราฟสุ่ม x 5 อัลกอริทึม) ไม่เกิน 2000 ขั้น")


def t_pres07_forest(S):
    """pres07: Prim = ต้นไม้ของส่วนที่มี Vertex 0 เท่านั้น, Kruskal = Forest 4 ส่วน และคำอธิบายในหน้าแยกสองอย่างนี้"""
    problems = []
    r = jsonbody(run(S.port, "pres07_disconnected.txt", "prim", 0))["steps"][-1]["result"]
    if r["complete"] or r["reached"] != [0, 1, 2, 3] or r["unreached"] != [4, 5, 6, 7, 8, 9] or r["total"] != 6:
        problems.append("prim pres07 %s" % {k: r[k] for k in ("complete", "reached", "total")})
    r = jsonbody(run(S.port, "pres07_disconnected.txt", "kruskal"))["steps"][-1]["result"]
    if not r["is_forest"] or r["components"] != 4 or r["total"] != 15 or len(r["mst"]) != 6:
        problems.append("kruskal pres07 %s" % {k: r[k] for k in ("is_forest", "components", "total")})
    with open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8") as f:
        html = f.read()
    line = next((l for l in html.splitlines() if '"pres07_disconnected.txt":' in l), "")
    for need in ("Prim", "Kruskal", "Minimum Spanning Forest", "ไม่ใช่ MST ของทั้งกราฟ"):
        if need not in line:
            problems.append("คำอธิบาย pres07 ไม่มี %r" % need)
    if "Prim/Kruskal ได้เป็นป่า" in line:
        problems.append("คำอธิบาย pres07 ยังรวม Prim กับ Kruskal เป็นป่า")
    return verdict(problems, "pres07: Prim ต้นไม้ส่วนเดียว / Kruskal Forest 4 ส่วน + คำอธิบายถูกต้อง")


def editor_core():
    """ข้อความ JavaScript ของ editor-core (ฟังก์ชันล้วน ไม่แตะ DOM) จาก web/index.html"""
    with open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8") as f:
        html = f.read()
    a = html.index("/* editor-core:start")
    b = html.index("/* editor-core:end */")
    return html, html[a:b]


def t_editor_limits(S):
    """ตัวแก้ไขกราฟในหน้าเว็บใช้ขีดจำกัดเดียวกับเซิร์ฟเวอร์ และกลุ่มตัวอย่างยังครบ"""
    problems = []
    html, core = editor_core()
    m = re.search(r"const GE_MAX_N = (\d+), GE_MAX_M = (\d+);", core)
    if not m or (int(m.group(1)), int(m.group(2))) != (web.MAX_N, web.MAX_M):
        problems.append("GE_MAX_N/GE_MAX_M ไม่ตรงกับ web.MAX_N/MAX_M: %s" % (m and m.groups()))
    for need in ('"ข้อมูลเดิม"', '"ข้อมูลเพิ่มเติมสำหรับนำเสนอ"', 'id="gtRows"', 'id="gtLoad"', 'id="gtImp"'):
        if need not in html:
            problems.append("ขาด " + need)
    if 'id="gtext"' in html:
        problems.append("ยังมี textarea เดิม (gtext) เป็นช่องแก้ไขหลัก")
    return verdict(problems, "editor-core ใช้ MAX_N=%d MAX_M=%d เท่าเซิร์ฟเวอร์ และมีโครงสร้างตัวแก้ไขครบ" % (web.MAX_N, web.MAX_M))


def t_editor_parity(S):
    """กฎตรวจสอบของตัวแก้ไข (JS) ตรงกับ parse_graph ของ backend: ผ่าน/ไม่ผ่าน, จำนวนเส้นที่ใช้, จำนวนที่ถูกข้าม
    ต้องมี node ในเครื่อง ถ้าไม่มีจะข้ามกรณีนี้ (นับเป็นผ่านพร้อมระบุว่าข้าม) ไม่ใช้ node กับส่วนอื่นของโปรเจกต์"""
    node = shutil.which("node")
    if not node:
        return "ข้าม: ไม่พบ node ในเครื่อง (ตรวจเทียบ editor-core กับ backend ไม่ได้)", True
    from input_loader import parse_graph
    _, core = editor_core()
    rnd = random.Random(20240601)
    ns = ["1", "2", "5", "5", "8", "30", "31", "0", "", "abc", "3.5", "-2", "+4", "007"]
    ws = ["0", "1", "3", "7", "2.5", ".5", "5.", "1e2", "+4", "-0", "-1", "-0.5", "x", "", "1e999", "inf", "nan"]
    cases = []
    for _ in range(600):
        n = rnd.choice(ns)
        nn = int(n) if n.lstrip("+-").isdigit() and 1 <= int(n) <= 30 else 5
        vs = [str(rnd.randrange(nn)) for _ in range(6)] + ["-1", str(nn), "", "abc", "1.5", "+2"]
        rows = [[rnd.choice(vs), rnd.choice(vs), rnd.choice(ws)] for _ in range(rnd.randrange(0, 8))]
        cases.append([n, rows])
    script = ("const CORE = " + json.dumps(core) + ";\n"
              "const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
              "const E = (new Function(CORE + '; return {geSerialize, geValidate};'))();\n"
              "const out = cases.map(([n, rows]) => { const rs = rows.map((r, i) => ({id: i + 1, u: r[0], v: r[1], w: r[2]}));"
              " const V = E.geValidate(n, rs); return {text: E.geSerialize(n, rs), valid: V.valid, used: V.used, skipped: V.skipped}; });\n"
              "console.log(JSON.stringify(out));\n")
    r = subprocess.run([node, "-e", script], input=json.dumps(cases), capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return "node ล้มเหลว: %s" % r.stderr[:200], False
    problems, valid = [], 0
    for c, o in zip(cases, json.loads(r.stdout)):
        warnings = []
        try:
            n, adj, edges = parse_graph(o["text"].splitlines(), warnings, max_n=web.MAX_N, max_m=web.MAX_M)
            ok = True
        except GraphError:
            ok = False
        if ok != o["valid"]:
            problems.append("ผ่าน/ไม่ผ่านต่างกัน %r client=%s server=%s" % (o["text"], o["valid"], ok))
        elif ok:
            valid += 1
            if len(edges) != o["used"] or len(warnings) != o["skipped"]:
                problems.append("จำนวนเส้น/ข้ามต่างกัน %r" % o["text"])
    if valid < 30:
        problems.append("กรณีที่ผ่านน้อยเกินไป (%d)" % valid)
    return verdict(problems, "editor-core เทียบ backend %d กรณี (ผ่านทั้งคู่ %d)" % (len(cases), valid))


def t_courier_semantics(S):
    """RouteBite Courier: cursor derived only from the current trace event, checked against REAL backend traces.
    Needs node (skipped with a note if absent). Expectations are written here independently of the page code."""
    node = shutil.which("node")
    if not node:
        return "ข้าม: ไม่พบ node ในเครื่อง (ตรวจ cursorOf กับ trace จริงไม่ได้)", True
    html, _ = editor_core()
    a = html.index("/* courier-core:start")
    b = html.index("/* courier-core:end */")
    core = html[a:b]
    traces = []
    for smp in web.list_samples(16384):
        if "bad_" in smp["name"]:
            continue
        n = int(smp["text"].split()[0])
        for algo in web.ALGORITHMS:
            body = {"graph_text": smp["text"], "algorithm": algo}
            if algo != "kruskal":
                body["start"] = 0
            if algo == "dijkstra":
                body["end"] = n - 1
            try:
                traces.append(web.run_request(body, {"trace_limit": web.TRACE_LIMIT, "max_n": web.MAX_N, "max_m": web.MAX_M}))
            except web.ApiError:
                pass
    rnd = random.Random(77)
    for _ in range(60):
        n = rnd.randint(2, 10)
        pairs = [(u, v) for u in range(n) for v in range(u + 1, n)]
        es = rnd.sample(pairs, rnd.randint(0, min(len(pairs), 2 * n)))
        text = "%d %d\n" % (n, len(es)) + "".join("%d %d %d\n" % (u, v, rnd.randint(0, 5)) for u, v in es)
        for algo in web.ALGORITHMS:
            body = {"graph_text": text, "algorithm": algo, "start": 0}
            if algo == "dijkstra":
                body["end"] = n - 1
            traces.append(web.run_request(body, {"trace_limit": web.TRACE_LIMIT, "max_n": web.MAX_N, "max_m": web.MAX_M}))
    script = ("const {cursorOf} = new Function(" + json.dumps(core) + " + '; return {cursorOf};')();\n"
              "const traces = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
              "console.log(JSON.stringify(traces.map(tr => tr.steps.map((s, i) => cursorOf(tr, i)))));\n")
    r = subprocess.run([node, "-e", script], input=json.dumps(traces), capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return "node ล้มเหลว: %s" % r.stderr[:200], False
    problems, steps = [], 0
    for tr, curs in zip(traces, json.loads(r.stdout)):
        edge_set = {(min(e[0], e[1]), max(e[0], e[1])) for e in tr["edges"]}
        for i, (ev, c) in enumerate(zip(tr["steps"], curs)):
            steps += 1
            f, t, a_, st = ev["focus"], ev["type"], tr["algo"], tr["params"].get("start")
            if a_ == "dfs":
                ex = ("vertex", st) if t == "init" else ("vertex", f["node"]) if t in ("visit", "skip") else ("none",)
            elif a_ == "bfs":
                ex = ("vertex", st) if t == "init" else ("vertex", f["node"]) if t == "dequeue" else ("vertex", f["from"]) if t == "discover" else ("none",)
            elif a_ == "dijkstra":
                ex = (("vertex", st) if t == "init" else ("vertex", f["node"]) if t in ("settle", "skip_stale", "stop")
                      else ("vertex", f["from"]) if t == "relax" else ("none",))
            elif a_ == "prim":
                ex = ("vertex", st) if t == "init" else ("edge", f["edge"][0], f["edge"][1]) if t in ("add", "skip") else ("none",)
            else:
                ex = ("edge", f["edge"][0], f["edge"][1]) if t in ("accept", "reject") else ("none",)
            if c["kind"] != ex[0]:
                problems.append("%s step %d: kind %s != %s" % (a_, i + 1, c["kind"], ex[0]))
            elif ex[0] == "vertex" and c["v"] != ex[1]:
                problems.append("%s step %d: vertex %s != %s" % (a_, i + 1, c["v"], ex[1]))
            elif ex[0] == "edge" and (sorted(c["e"]) != sorted(ex[1:]) or (min(c["e"]), max(c["e"])) not in edge_set):
                problems.append("%s step %d: edge %s" % (a_, i + 1, c["e"]))
    return verdict(problems, "courier: %d traces / %d steps, ตำแหน่งตรงกับ event ของ trace จริงทุก step" % (len(traces), steps))


def t_production_constraints(S):
    """ข้อกำหนดที่เจ้าของอนุมัติ: ฟอนต์ Option B ไม่มีไฟล์ฟอนต์/ลิงก์ภายนอก ไม่มีสกูตเตอร์ตัวที่สองบนรางเวลา และ Inspector เปิด/ปิดได้"""
    problems = []
    with open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8") as f:
        html = f.read()
    if '.bname{font-family:"Avenir Next","Segoe UI",system-ui,sans-serif' not in html:
        problems.append("ชื่อแบรนด์ไม่ใช่ฟอนต์ Option B")
    if "@font-face" in html or re.search(r"https?://(?!www\.w3\.org/2000/svg)", html):
        problems.append("มี @font-face หรือลิงก์ภายนอก")
    if re.search(r'class="scoot"|\.rail \.scoot', html) or 'class="stepdot"' not in html:
        problems.append("รางเวลาต้องมีเฉพาะตัวบอก step กลาง ๆ (ห้ามมีสกูตเตอร์ตัวที่สอง)")
    for need in ('data-sec="', 'aria-expanded="', 'aria-controls="exs-', "function placeCourier", "function placeLabels", "courier-core:start", 'id="capA"', 'id="capB"'):
        if need not in html:
            problems.append("ขาด " + need)
    if re.search(r"ต้นแบบ|prototype|__TRACES|__SAMPLES", html, re.I):
        problems.append("ยังมีร่องรอยของ prototype ใน production")
    return verdict(problems, "production: ฟอนต์ Option B, ไม่มีไฟล์ฟอนต์/ลิงก์ภายนอก, รางเวลาไม่มีสกูตเตอร์, Inspector เปิด/ปิดได้")


def t_prim_kruskal_events(S):
    problems = []
    b = jsonbody(run(S.port, "test4.txt", "prim", 0))
    res = b["steps"][-1]["result"]
    if res.get("unreached") != [3, 4]:
        problems.append("prim test4 unreached %s" % res.get("unreached"))
    b = jsonbody(run(S.port, "kruskal_cycle.txt", "kruskal"))
    if not any(s["type"] == "reject" and s["focus"]["edge"] == [0, 2, 2] for s in b["steps"]):
        problems.append("kruskal ไม่มี reject [0,2,2]")
    b = jsonbody(run(S.port, "kruskal_cycle.txt", "prim", 0))
    if not any(s["type"] == "skip" for s in b["steps"]):
        problems.append("prim ไม่มี skip")
    return verdict(problems, "prim test4 unreached [3,4], kruskal reject [0,2,2], prim skip")


def t_internal_error(S):
    problems = []
    original = web.dfs

    def boom(*a, **k):
        raise RuntimeError("secret /path/to/x")
    web.dfs = boom
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            r = run(S.port, "test1.txt", "dfs", 0)
    finally:
        web.dfs = original
    text = r[2].decode("utf-8")
    b = strict_json(r[2])
    if r[0] != 500 or b.get("code") != "internal_error" or b["error"] != "เกิดข้อผิดพลาดภายในเซิร์ฟเวอร์":
        problems.append("500 %s" % text)
    if "secret" in text or "Traceback" in text or "/path" in text:
        problems.append("รั่วข้อความ exception")
    if "RuntimeError" not in err.getvalue() or "Traceback" not in err.getvalue():
        problems.append("stderr ไม่มี traceback")
    if "graph_text" in err.getvalue():
        problems.append("stderr มี body")
    if run(S.port, "test1.txt", "dfs", 0)[0] != 200:
        problems.append("เซิร์ฟเวอร์ไม่กลับมาปกติ")
    return verdict(problems, "ข้อผิดพลาดภายใน -> 500 ทั่วไป ไม่รั่ว, traceback ลง stderr")


def t_timeout():
    problems = []
    with Running(timeout=0.5) as S:
        stall = socket.create_connection(("127.0.0.1", S.port))
        try:
            t0 = time.perf_counter()
            r = req(S.port, "GET", "/api/samples", timeout=5)
            dt = time.perf_counter() - t0
            if r[0] != 200:
                problems.append("คำขอถัดไปได้ %d" % r[0])
            if dt > 2.0:
                problems.append("รอ %.2fs" % dt)
        finally:
            stall.close()
        # ส่งแค่ครึ่งเดียวของ header แล้วเงียบ
        half = socket.create_connection(("127.0.0.1", S.port))
        try:
            half.sendall(b"GET /api/samples HTTP/1.1\r\nHost: 127.")
            t0 = time.perf_counter()
            r = req(S.port, "GET", "/api/samples", timeout=5)
            if r[0] != 200 or time.perf_counter() - t0 > 2.0:
                problems.append("header ค้างครึ่งทางบล็อกนาน")
        finally:
            half.close()
        # ประกาศ body แต่ไม่ส่ง
        part = socket.create_connection(("127.0.0.1", S.port))
        try:
            part.sendall(("POST /api/run HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nContent-Type: application/json\r\n"
                          "Content-Length: 100\r\n\r\n{" % S.port).encode())
            t0 = time.perf_counter()
            r = req(S.port, "GET", "/api/samples", timeout=5)
            if r[0] != 200 or time.perf_counter() - t0 > 2.0:
                problems.append("body ค้างครึ่งทางบล็อกนาน")
        finally:
            part.close()
    return verdict(problems, "ไคลเอนต์ค้าง (timeout 0.5s) ไม่บล็อกคำขอถัดไปเกิน timeout")


def t_security_headers(S):
    problems = []
    g = {"graph_text": "1 0", "algorithm": "kruskal"}
    resps = [req(S.port, "GET", "/api/samples"), req(S.port, "GET", "/nope"), req(S.port, "PUT", "/api/run"),
             req(S.port, "GET", "/", host="evil.example"), post_run(S.port, g), post_run(S.port, b"{x"),
             req(S.port, "GET", "/")]
    for r in resps:
        h = r[1]
        if h.get("cache-control") != "no-store" or h.get("x-content-type-options") != "nosniff":
            problems.append("header พื้นฐาน %d" % r[0])
        if h.get("content-security-policy") != web.CSP or "frame-ancestors 'none'" not in web.CSP \
                or "default-src 'none'" not in web.CSP:
            problems.append("CSP %d" % r[0])
        if r[0] != 200 or "html" not in h.get("content-type", ""):
            if h.get("content-type") != "application/json; charset=utf-8":
                problems.append("content-type %d %s" % (r[0], h.get("content-type")))
    return verdict(problems, "ทุกคำตอบมี Cache-Control/nosniff/CSP และ Content-Type ถูกต้อง")


def t_english_errors(S):
    """ข้อมูลข้อผิดพลาดภาษาอังกฤษ (message_en / reason / line) เพิ่มเข้ามาโดยไม่กระทบ code, error (ไทย) และผลสำเร็จ"""
    import re
    problems = []

    def check(label, r, status, code, reason=None, line="skip"):
        b = jsonbody(r)
        en = b.get("message_en")
        if r[0] != status or b.get("code") != code:
            problems.append("%s: %d %s" % (label, r[0], b.get("code")))
            return
        if not isinstance(en, str) or not en or not en.isascii() or is_thai(en):
            problems.append("%s: message_en %r" % (label, en))
        if not is_thai(b.get("error", "")):
            problems.append("%s: error ไม่ใช่ไทย" % label)
        if reason is not None and b.get("reason") != reason:
            problems.append("%s: reason %r != %r" % (label, b.get("reason"), reason))
        if line != "skip" and ("line" not in b or b["line"] != line):
            problems.append("%s: line %r != %r" % (label, b.get("line"), line))

    # ไฟล์ผิดรูปแบบ: reason และ line ต้องตรง และ message_en ตรงกับเลขบรรทัด
    for name, reason in (("test8_bad_range.txt", "vertex_out_of_range"), ("test9_bad_count.txt", "edge_count_mismatch"),
                         ("test10_bad_negative.txt", "negative_weight"), ("test11_bad_number.txt", "not_a_number")):
        r = run(S.port, name, "dfs", 0)
        b = jsonbody(r)
        check(name, r, 400, "invalid_graph", reason)
        if reason == "edge_count_mismatch":
            if b.get("line") is not None:
                problems.append("%s: line ต้องเป็น null" % name)
        else:
            if not isinstance(b.get("line"), int) or ("Line %d" % b["line"]) not in b.get("message_en", ""):
                problems.append("%s: line/message_en %r %r" % (name, b.get("line"), b.get("message_en")))
    # ข้อผิดพลาดอื่นที่ผูกกับกราฟ
    check("ว่าง", post_run(S.port, {"graph_text": "# x", "algorithm": "dfs", "start": 0}), 400, "invalid_graph",
          "empty_graph", None)
    check("N เกิน", post_run(S.port, {"graph_text": "31 0", "algorithm": "kruskal"}), 422, "graph_too_large",
          "n_limit", None)
    check("M เกิน", post_run(S.port, {"graph_text": "5 101", "algorithm": "kruskal"}), 422, "graph_too_large",
          "m_limit", None)
    check("start นอกช่วง", post_run(S.port, {"graph_text": sample_text("test1.txt"), "algorithm": "dfs", "start": 5}),
          400, "invalid_vertex", "vertex_out_of_range", None)
    # ข้อผิดพลาดระดับ HTTP/คำขอ
    check("bad_request", post_run(S.port, {"algorithm": "dfs"}), 400, "bad_request")
    check("bad_json", post_run(S.port, b"{x"), 400, "bad_json")
    check("404", req(S.port, "GET", "/nope"), 404, "not_found")
    check("405", req(S.port, "PUT", "/api/run"), 405, "method_not_allowed")
    check("403", req(S.port, "GET", "/", host="evil.example"), 403, "bad_host")
    check("415", req(S.port, "POST", "/api/run", body=b"{}", headers={"Content-Type": "text/plain"}),
          415, "unsupported_media_type")
    # ทุก code ที่ web.py ใช้ต้องมีข้อความอังกฤษมาตรฐาน
    with open(os.path.join(ROOT, "src", "web.py"), encoding="utf-8") as f:
        src = f.read()
    used = set(re.findall(r'(?:ApiError|_error)\(\s*\d+,\s*"([a-z_]+)"', src))
    missing = sorted(c for c in used if c not in web.EN_DEFAULT)
    if missing or not used:
        problems.append("code ไม่มี EN_DEFAULT: %s" % missing)
    # ผลสำเร็จต้องมี key เดิมเท่านั้น
    b = jsonbody(run(S.port, "test1.txt", "dijkstra", 0, 4))
    if set(b) != {"algo", "params", "n", "edges", "warnings", "warnings_en", "steps"} or \
            any(k in b for k in ("message_en", "reason", "line")):
        problems.append("รูปแบบผลสำเร็จเปลี่ยน %s" % sorted(b))
    # CLI ยังได้ข้อความไทยเดิม
    try:
        load_graph(os.path.join(HERE, "test8_bad_range.txt"), [])
    except GraphError as e:
        if not is_thai(str(e)) or str(e).isascii() or e.reason != "vertex_out_of_range":
            problems.append("GraphError CLI %r" % str(e))
    return verdict(problems, "message_en/reason/line ครบ, code และ error ไทยเดิม, ผลสำเร็จไม่เปลี่ยน")


def t_warnings_en(S):
    """warnings (ไทย) กับ warnings_en ต้องคู่ขนานกัน ลำดับ/จำนวนตรงกัน และไม่มีคำเตือน -> []"""
    problems = []
    b = jsonbody(run(S.port, "test5.txt", "kruskal"))
    w, en = b["warnings"], b["warnings_en"]
    if len(w) != 2 or len(en) != 2:
        problems.append("จำนวน %d/%d" % (len(w), len(en)))
    else:
        expect = []
        load_graph(os.path.join(HERE, "test5.txt"), expect)
        if w != expect:
            problems.append("warnings ไทยเปลี่ยน")
        if not all(is_thai(x) for x in w) or not all(x.isascii() and not is_thai(x) for x in en):
            problems.append("ภาษาผิด")
        for t, e in zip(w, en):     # บรรทัดที่อ้างถึงต้องตรงกันทั้งสองรายการ
            if t.split(":")[0].replace("บรรทัด", "Line") != e.split(":")[0]:
                problems.append("ไม่คู่ขนาน %r / %r" % (t, e))
        if "self-loop" not in " ".join(en) or "duplicates line" not in " ".join(en):
            problems.append("ไม่ระบุชนิดเส้น %s" % en)
    # เส้นวนกลับและเส้นซ้ำ (u v / v u) ระบุเส้นที่ถูกข้ามชัดเจน
    g = "3 4\n0 0 1\n0 1 2\n1 0 3\n1 2 1\n"
    b = jsonbody(post_run(S.port, {"graph_text": g, "algorithm": "kruskal"}))
    if b["warnings_en"] != ["Line 2: self-loop (0 0) skipped",
                            "Line 4: edge (0,1) duplicates line 3 and was skipped (u v and v u are the same edge)"] \
            or len(b["warnings"]) != 2:
        problems.append("ข้อความ en %s" % b["warnings_en"])
    # ไม่มีคำเตือน -> [] ทั้งคู่
    for name in ("test1.txt", "test7.txt"):
        b = jsonbody(run(S.port, name, "kruskal"))
        if b["warnings"] != [] or b["warnings_en"] != []:
            problems.append("%s ต้องว่าง" % name)
    return verdict(problems, "warnings_en คู่ขนาน warnings (self-loop/ซ้ำ/ว่าง)")


def t_no_cors(S):
    # ยิงเพิ่ม (รวม preflight) แล้วตรวจ "ทุกคำตอบ" ที่เก็บไว้ตลอดการทดสอบ
    for origin in ("http://127.0.0.1:%d" % S.port, "http://evil.example"):
        req(S.port, "OPTIONS", "/api/run", headers={"Origin": origin, "Access-Control-Request-Method": "POST"})
        post_run(S.port, {"graph_text": "1 0", "algorithm": "kruskal"}, headers={"Origin": origin})
    bad = [(m, p, st) for m, p, st, h in ALL_RESPONSES if any(k.startswith("access-control-") for k in h)]
    return "ตรวจ %d คำตอบ ไม่มี Access-Control-* เลย (พบ %d)" % (len(ALL_RESPONSES), len(bad)), not bad


def main():
    failed = 0
    results = []
    with Running() as S:
        shared = [
            ("W1", "make_server/argparse", "ผูก 127.0.0.1, --port, ไม่มี --host", t_bind),
            ("W2", "GET /api/samples", "whitelist ไฟล์ตัวอย่าง", t_samples),
            ("W3", "GET path แปลก", "path traversal -> 404", t_paths),
            ("W4", "GET /", "index.html หรือ 404 JSON", t_index),
            ("W5", "ทุกเส้นทาง", "วิธีผิด -> 405 + Allow", t_methods),
            ("W6", "Host/Origin", "ป้องกัน DNS rebinding/CSRF", t_host_origin),
            ("W7", "POST /api/run", "Content-Type/Content-Length", t_post_headers),
            ("W8", "POST /api/run", "body ใหญ่เกิน -> 413", t_too_large),
            ("W9", "POST /api/run", "คำขอผิดรูป -> 400", t_bad_requests),
            ("W10", "test1.txt", "5 อัลกอริทึม ตรง README", t_algorithms),
            ("W11", "ทุกไฟล์ตัวอย่าง", "ผลเท่า CLI, warnings", t_all_samples),
            ("W12", "ขีดจำกัดกราฟ", "N/M เกิน -> 422", t_graph_limits),
            ("W13", "make_collector", "หยุดสร้างที่ limit+1", t_collector),
            ("W14", "กราฟใหญ่สุด", "ไม่เกิน TRACE_LIMIT", t_largest),
            ("W15", "test4/kruskal_cycle", "event เฉพาะกรณี", t_prim_kruskal_events),
            ("W25", "ตัวแก้ไขกราฟ", "ขีดจำกัด/โครงสร้าง", t_editor_limits),
            ("W26", "ตัวแก้ไขกราฟ", "กฎเทียบ backend", t_editor_parity),
            ("W27", "RouteBite Courier", "ตำแหน่งตรงกับ trace", t_courier_semantics),
            ("W28", "production", "ข้อกำหนดที่อนุมัติ", t_production_constraints),
            ("W24", "pres07", "Prim ต้นไม้ / Kruskal Forest", t_pres07_forest),
            ("W16", "monkeypatch", "500 ไม่รั่วข้อมูล", t_internal_error),
            ("W17", "ทุกคำตอบ", "security headers", t_security_headers),
            ("W22", "ข้อผิดพลาด", "message_en / reason / line", t_english_errors),
            ("W23", "warnings_en", "คู่ขนานกับ warnings", t_warnings_en),
        ]
        for cid, f, algo, fn in shared:
            results.append((cid, f, algo, fn, S))
        extra = [
            ("W18", "trace_limit=5", "422 trace_limit", t_trace_limit_http, None),
            ("W19", "ค่าเริ่มต้น", "ข้อความขีดจำกัด 2,000", t_message_2000, None),
            ("W20", "timeout=0.5", "ไคลเอนต์ค้าง", t_timeout, None),
        ]
        outputs = []
        for cid, f, algo, fn, srv in results + extra:
            try:
                actual, ok = fn(srv) if srv is not None else fn()
            except Exception as e:      # ข้อผิดพลาดในตัวทดสอบเองถือว่าไม่ผ่าน
                import traceback
                traceback.print_exc()
                actual, ok = "ข้อยกเว้น %r" % e, False
            failed += not ok
            outputs.append(cid)
            print("[%s] %-4s %-22s %-34s %s" % ("ผ่าน" if ok else "ไม่ผ่าน", cid, f, algo, actual))
        actual, ok = t_no_cors(S)
        failed += not ok
        print("[%s] %-4s %-22s %-34s %s" % ("ผ่าน" if ok else "ไม่ผ่าน", "W21", "ทุกคำตอบ", "ไม่มี Access-Control-*", actual))
    total = len(outputs) + 1
    print("\n" + ("ผ่านทั้งหมด %d กรณี" % total if not failed else "ไม่ผ่าน %d กรณี" % failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
