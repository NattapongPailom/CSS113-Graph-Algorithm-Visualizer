"""เซิร์ฟเวอร์ HTTP ภายในเครื่อง (backend ของหน้าแสดงผล)

วิธีใช้:
    python src/web.py [--port N]       (ค่าเริ่มต้น 8000 ผูกกับ 127.0.0.1 เท่านั้น)

เส้นทางที่มี: GET /   GET /api/samples   POST /api/run
ใช้ไลบรารีมาตรฐานเท่านั้น ประมวลผลทีละคำขอ (ไม่ใช้ thread)
"""
import argparse
import glob
import json
import os
import socket
import sys
import traceback
from http.server import BaseHTTPRequestHandler, HTTPServer

from input_loader import GraphError, parse_graph
from algorithms import bfs, dfs, dijkstra, kruskal, prim
from main import parse_vertex

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX_PATH = os.path.join(ROOT, "web", "index.html")

BIND_HOST = "127.0.0.1"
TRACE_LIMIT = 2000
MAX_N = 30
MAX_M = 100
MAX_BODY = 16384        # ไบต์
REQUEST_TIMEOUT = 5     # วินาทีต่อการเชื่อมต่อ

DEFAULT_CFG = {"trace_limit": TRACE_LIMIT, "max_n": MAX_N, "max_m": MAX_M, "max_body": MAX_BODY}

ALGORITHMS = ("dfs", "bfs", "dijkstra", "prim", "kruskal")
NEEDS_START = ("dfs", "bfs", "dijkstra", "prim")
LIMIT_WORD = "เกินขีดจำกัด"
LIMIT_HINT = " (กราฟใหญ่เกินกว่าที่หน้าแสดงผลรองรับ ให้ใช้ CLI แทน)"
LIMIT_HINT_EN = " (the graph is too large for the page; use the CLI instead)"

CSP = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
       "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
ROUTES = {"/": "GET", "/api/samples": "GET", "/api/run": "POST"}


class TraceLimitExceeded(Exception):
    """จำนวนขั้นตอนของ trace เกินขีดจำกัด"""


def make_collector(limit):
    """คืน (events, callback) callback โยน TraceLimitExceeded ก่อนเก็บ event ที่ทำให้เกิน limit"""
    events = []

    def callback(event):
        if len(events) + 1 > limit:
            raise TraceLimitExceeded()
        events.append(event)
    return events, callback


# ข้อความอังกฤษมาตรฐานของแต่ละ code (ใช้เมื่อไม่ได้ระบุ message_en เฉพาะกรณี)
EN_DEFAULT = {
    "bad_request": "The request is invalid",
    "bad_json": "The request body is not valid JSON",
    "invalid_graph": "The graph is invalid",
    "invalid_vertex": "The vertex is invalid",
    "graph_too_large": "The graph is too large for the page; use the CLI instead",
    "trace_limit": "Too many steps to display; use the CLI instead",
    "unsupported_media_type": "Content-Type must be application/json",
    "length_required": "Content-Length is required",
    "too_large": "The request body is too large",
    "bad_host": "Invalid Host header",
    "bad_origin": "Invalid Origin header",
    "not_found": "Page not found",
    "method_not_allowed": "Method not allowed for this path",
    "internal_error": "Internal server error",
}


class ApiError(Exception):
    def __init__(self, status, code, message, message_en=None, **extra):
        Exception.__init__(self, message)
        self.status, self.code, self.message, self.message_en, self.extra = \
            status, code, message, message_en, extra


def _graph_extra(e):
    """ข้อมูลเสริมจาก GraphError: reason (รหัสละเอียด) และ line (None ถ้าไม่เกี่ยวกับบรรทัด)"""
    return {"reason": e.reason, "line": e.line}


def _vertex(body, key, n):
    value = body.get(key)
    if value is None:
        raise ApiError(400, "bad_request", "ต้องระบุ '%s'" % key, "'%s' is required" % key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ApiError(400, "bad_request", "'%s' ต้องเป็นจำนวนเต็ม" % key,
                       "'%s' must be an integer" % key)
    try:
        return parse_vertex(str(value), n)
    except GraphError as e:
        raise ApiError(400, "invalid_vertex", str(e), e.message_en, **_graph_extra(e))


def run_request(body, cfg):
    """ตรวจ body (dict) แล้วรันอัลกอริทึม คืน dict ผลลัพธ์ หรือโยน ApiError"""
    text = body.get("graph_text")
    if not isinstance(text, str):
        raise ApiError(400, "bad_request", "ต้องระบุ 'graph_text' เป็นข้อความ",
                       "'graph_text' is required and must be a string")
    algo = body.get("algorithm")
    if algo not in ALGORITHMS:
        raise ApiError(400, "bad_request",
                       "'algorithm' ต้องเป็นหนึ่งใน: " + ", ".join(ALGORITHMS),
                       "'algorithm' must be one of: " + ", ".join(ALGORITHMS))

    warnings = []
    warnings_en = []
    try:
        n, adj, edges = parse_graph(text.splitlines(), warnings,
                                    max_n=cfg["max_n"], max_m=cfg["max_m"], warnings_en=warnings_en)
    except GraphError as e:
        if LIMIT_WORD in str(e):
            raise ApiError(422, "graph_too_large", str(e) + LIMIT_HINT,
                           e.message_en + LIMIT_HINT_EN, **_graph_extra(e))
        raise ApiError(400, "invalid_graph", str(e), e.message_en, **_graph_extra(e))

    params = {}
    if algo in NEEDS_START:
        params["start"] = _vertex(body, "start", n)
    if algo == "dijkstra":
        params["end"] = _vertex(body, "end", n)

    events, cb = make_collector(cfg["trace_limit"])
    try:
        if algo == "dfs":
            dfs(adj, params["start"], trace=cb)
        elif algo == "bfs":
            bfs(adj, params["start"], trace=cb)
        elif algo == "dijkstra":
            dijkstra(n, adj, params["start"], params["end"], trace=cb)
        elif algo == "prim":
            prim(n, adj, params["start"], trace=cb)
        else:
            kruskal(n, edges, trace=cb)
    except TraceLimitExceeded:
        raise ApiError(422, "trace_limit",
                       "ขั้นตอนเกิน {:,} ขั้น แสดงผลไม่ได้ ให้ใช้ CLI แทน".format(cfg["trace_limit"]),
                       "More than {:,} steps; too many to display. Use the CLI instead".format(cfg["trace_limit"]),
                       limit=cfg["trace_limit"])

    return {
        "algo": algo,
        "params": params,
        "n": n,
        "edges": [list(e) for e in edges],
        "warnings": warnings,
        "warnings_en": warnings_en,
        "steps": [dict(step=i, **ev) for i, ev in enumerate(events)],
    }


def list_samples(max_body):
    """ไฟล์ตัวอย่างจาก whitelist ฝั่งเซิร์ฟเวอร์ (ไม่รับพาธจากไคลเอนต์)

    group "original" = tests/test*.txt และ web/samples/*.txt (ข้อมูลเดิม)
    group "presentation" = web/samples/presentation/*.txt (ข้อมูลเพิ่มเติมสำหรับนำเสนอ)
    ชื่อซ้ำกับข้อมูลเดิมจะถูกข้าม ข้อมูลเดิมมาก่อนเสมอ
    """
    groups = (
        ("original", glob.glob(os.path.join(ROOT, "tests", "test*.txt")) +
         glob.glob(os.path.join(ROOT, "web", "samples", "*.txt"))),
        ("presentation", glob.glob(os.path.join(ROOT, "web", "samples", "presentation", "*.txt"))),
    )
    found = {}
    result = []
    for group, paths in groups:
        names = {}
        for p in paths:
            name = os.path.basename(p)
            try:
                if name in found or name in names or not os.path.isfile(p) \
                        or os.path.getsize(p) > max_body:
                    continue
                with open(p, encoding="utf-8-sig") as f:
                    names[name] = f.read()
            except (OSError, UnicodeDecodeError):
                continue
        found.update(names)
        result += [{"name": k, "group": group, "text": names[k]} for k in sorted(names)]
    return result


class Handler(BaseHTTPRequestHandler):
    timeout = REQUEST_TIMEOUT
    server_version = "GraphWeb"
    sys_version = ""

    def log_message(self, format, *args):
        pass    # ไม่บันทึกคำขอ (กันหลุดข้อมูล) traceback ของ 500 พิมพ์แยกต่างหาก

    # ---- ส่งผลลัพธ์ ----
    def _send(self, status, payload, ctype, allow=None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", CSP)
        if allow:
            self.send_header("Allow", allow)
        if status >= 400:
            self.close_connection = True
            self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def _json(self, status, obj, allow=None):
        data = json.dumps(obj, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self._send(status, data, "application/json; charset=utf-8", allow)

    def _error(self, status, code, message, allow=None, message_en=None, **extra):
        body = {"error": message, "code": code,
                "message_en": message_en or EN_DEFAULT.get(code) or "Request failed (HTTP %d)" % status}
        body.update(extra)
        self._json(status, body, allow)

    def send_error(self, code, message=None, explain=None):
        """ข้อผิดพลาดระดับโปรโตคอล (เช่น วิธีที่ไม่รู้จัก) ตอบเป็น JSON ไทย"""
        self._error(code, "http_%d" % code, "คำขอไม่ถูกต้อง (HTTP %d)" % code,
                    message_en="Invalid request (HTTP %d)" % code)

    def _cfg(self):
        """ค่าจำกัดของเซิร์ฟเวอร์ (เมื่อรันภายใต้ Vercel ไม่มี server.cfg จึงใช้ค่าเริ่มต้น)"""
        return getattr(self.server, "cfg", None) or DEFAULT_CFG

    # ---- ตรวจคำขอ ----
    def _check_origin(self):
        port = self.server.server_address[1]
        hosts = ("127.0.0.1:%d" % port, "localhost:%d" % port)
        host = self.headers.get("Host")
        if host is None or host.strip().lower() not in hosts:
            self._error(403, "bad_host", "Host ไม่ถูกต้อง")
            return False
        origin = self.headers.get("Origin")
        if origin is not None and origin.strip().lower() not in tuple("http://" + h for h in hosts):
            self._error(403, "bad_origin", "Origin ไม่ถูกต้อง")
            return False
        return True

    def _dispatch(self):
        try:
            if not self._check_origin():
                return
            path = self.path.split("?", 1)[0].split("#", 1)[0]
            if path not in ROUTES:
                self._error(404, "not_found", "ไม่พบหน้าที่ร้องขอ")
                return
            if self.command != ROUTES[path]:
                self._error(405, "method_not_allowed", "ไม่รองรับวิธี %s สำหรับเส้นทางนี้" % self.command,
                            allow=ROUTES[path],
                            message_en="Method %s is not allowed for this path" % self.command)
                return
            if path == "/":
                self._index()
            elif path == "/api/samples":
                self._json(200, {"samples": list_samples(self._cfg()["max_body"])})
            else:
                self._run()
        except (TimeoutError, ConnectionError):
            self.close_connection = True
        except Exception:
            traceback.print_exc(file=sys.stderr)
            try:
                self._error(500, "internal_error", "เกิดข้อผิดพลาดภายในเซิร์ฟเวอร์")
            except Exception:
                self.close_connection = True

    def _index(self):
        try:
            with open(INDEX_PATH, "rb") as f:
                data = f.read()
        except OSError:
            self._error(404, "not_found", "ยังไม่มีหน้าเว็บ (web/index.html)",
                        message_en="The web page (web/index.html) does not exist yet")
            return
        self._send(200, data, "text/html; charset=utf-8")

    def _run(self):
        try:
            self._json(200, self._run_inner())
        except ApiError as e:
            self._error(e.status, e.code, e.message, message_en=e.message_en, **e.extra)
            if e.status == 413:
                self._drain()

    def _drain(self):
        """หลังตอบ 413 ทิ้งข้อมูลที่ค้างอยู่ช่วงสั้น ๆ (ไม่อ่าน body เพื่อประมวลผล)
        กัน TCP reset ที่ทำให้ไคลเอนต์ไม่เห็นคำตอบ; จำกัดทั้งเวลาและปริมาณ"""
        try:
            self.connection.shutdown(socket.SHUT_WR)
            self.connection.settimeout(0.2)
            left = 4 * MAX_BODY
            while left > 0:
                chunk = self.connection.recv(4096)
                if not chunk:
                    break
                left -= len(chunk)
        except OSError:
            pass

    def _run_inner(self):
        ctype = (self.headers.get("Content-Type") or "").strip().lower().replace(" ", "")
        if ctype not in ("application/json", "application/json;charset=utf-8"):
            raise ApiError(415, "unsupported_media_type", "Content-Type ต้องเป็น application/json")
        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            raise ApiError(411, "length_required", "ต้องระบุ Content-Length")
        try:
            length = int(raw_len)
        except ValueError:
            raise ApiError(400, "bad_request", "Content-Length ไม่ถูกต้อง", "Content-Length is invalid")
        if length < 0:
            raise ApiError(400, "bad_request", "Content-Length ไม่ถูกต้อง", "Content-Length is invalid")
        cfg = self._cfg()
        if length > cfg["max_body"]:
            raise ApiError(413, "too_large", "ข้อมูลที่ส่งใหญ่เกิน %s ไบต์" % format(cfg["max_body"], ","),
                           "The request body exceeds %s bytes" % format(cfg["max_body"], ","))
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise ApiError(400, "bad_request", "ข้อมูลที่ส่งมาไม่ครบ", "The request body is incomplete")
        try:
            body = json.loads(raw.decode("utf-8"))
        except UnicodeDecodeError:
            raise ApiError(400, "bad_json", "ข้อมูลไม่ใช่ข้อความ UTF-8", "The request body is not UTF-8 text")
        except (ValueError, RecursionError):
            raise ApiError(400, "bad_json", "ข้อมูลไม่ใช่ JSON ที่ถูกต้อง")
        if not isinstance(body, dict):
            raise ApiError(400, "bad_json", "ข้อมูลต้องเป็น JSON object", "The request body must be a JSON object")
        return run_request(body, cfg)

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_HEAD = _dispatch


def make_server(port=8000, *, trace_limit=TRACE_LIMIT, max_n=MAX_N, max_m=MAX_M,
                max_body=MAX_BODY, timeout=None):
    """สร้างเซิร์ฟเวอร์ที่ผูกกับ 127.0.0.1 เท่านั้น (port=0 ให้ระบบเลือกพอร์ตว่าง)"""
    if timeout is None:
        timeout = REQUEST_TIMEOUT
    handler = type("BoundHandler", (Handler,), {"timeout": timeout})
    server = HTTPServer((BIND_HOST, port), handler)
    server.cfg = {"trace_limit": trace_limit, "max_n": max_n, "max_m": max_m, "max_body": max_body}
    return server


def build_parser():
    p = argparse.ArgumentParser(description="เซิร์ฟเวอร์หน้าแสดงผลอัลกอริทึมกราฟ (127.0.0.1 เท่านั้น)")
    p.add_argument("--port", type=int, default=8000, help="พอร์ต (ค่าเริ่มต้น 8000)")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    if not 0 <= args.port <= 65535:
        print("ข้อผิดพลาด: พอร์ตต้องอยู่ในช่วง 0..65535", file=sys.stderr)
        return 2
    try:
        server = make_server(args.port)
    except OSError as e:
        print("ข้อผิดพลาด: เปิดพอร์ต %d ไม่ได้ (%s)" % (args.port, e.strerror), file=sys.stderr)
        return 2
    print("เปิดที่ http://127.0.0.1:%d/ (กด Ctrl+C เพื่อหยุด)" % server.server_address[1], flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
