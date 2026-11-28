"""ส่วนรับข้อมูล: อ่านไฟล์กราฟและตรวจความถูกต้อง

รูปแบบไฟล์:
    N M
    u1 v1 w1
    ...
    uM vM wM
จุดยอดเป็นเลข 0..N-1 กราฟไม่มีทิศทาง u v กับ v u ถือเป็นเส้นเดียวกัน

คืนค่า (n, adj, edges)
    n      จำนวนจุดยอด
    adj    dict จุดยอด -> [(เพื่อนบ้าน, น้ำหนัก), ...] เรียงตามเลขเพื่อนบ้าน
    edges  [(u, v, w)] โดย u < v ไม่มีเส้นซ้ำ
"""
import os
import sys


class GraphError(Exception):
    """ไฟล์กราฟหรือข้อมูลที่ระบุไม่ถูกต้อง (ข้อความเป็นภาษาไทย)
    reason / line / message_en เป็นข้อมูลเสริมสำหรับ API (ไม่กระทบข้อความไทยที่ CLI แสดง)"""
    def __init__(self, message, reason=None, line=None, message_en=None):
        Exception.__init__(self, message)
        self.reason, self.line, self.message_en = reason, line, message_en


def resolve_path(path):
    """หาไฟล์จากพาธที่ให้มา ถ้าไม่เจอให้ลองหาจากโฟลเดอร์โปรเจกต์
    (กันกรณีรันจาก VS Code แล้วโฟลเดอร์ปัจจุบันไม่ใช่โฟลเดอร์โปรเจกต์)"""
    path = path.strip().strip('"')
    if os.path.isfile(path):
        return path
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    alt = os.path.join(root, path)
    if os.path.isfile(alt):
        return alt
    raise GraphError("ไม่พบไฟล์: %s" % path, "file_not_found", None,
                     "File not found: %s" % path)


def _to_number(token, line_no):
    try:
        return int(token)
    except ValueError:
        pass
    try:
        value = float(token)
    except ValueError:
        raise GraphError("บรรทัด %d: '%s' ไม่ใช่ตัวเลข" % (line_no, token), "not_a_number", line_no,
                         "Line %d: '%s' is not a number" % (line_no, token))
    if value != value or value in (float("inf"), float("-inf")):
        raise GraphError("บรรทัด %d: ค่า '%s' ใช้ไม่ได้" % (line_no, token), "invalid_value", line_no,
                         "Line %d: value '%s' is not allowed" % (line_no, token))
    return value


def _to_int(token, line_no, what):
    try:
        return int(token)
    except ValueError:
        raise GraphError("บรรทัด %d: %s ต้องเป็นจำนวนเต็ม (ได้ '%s')" % (line_no, what, token),
                         "not_an_integer", line_no,
                         "Line %d: %s must be an integer (got '%s')" % (line_no, what, token))


def load_graph(path, warnings=None):
    """อ่านกราฟจากไฟล์

    เส้นวนกลับจุดเดิมและเส้นซ้ำจะถูกข้ามพร้อมคำเตือน (เก็บเส้นที่เจอก่อน)
    ส่วนข้อผิดพลาดอื่น เช่น จุดยอดนอกช่วง น้ำหนักติดลบ จำนวนบรรทัดไม่ตรง M จะโยน GraphError
    warnings: list ที่ใช้เก็บคำเตือน ถ้าไม่ส่งมาจะพิมพ์ออก stderr
    """
    file_path = resolve_path(path)
    try:
        with open(file_path, encoding="utf-8-sig") as f:
            raw_lines = f.read().splitlines()
    except UnicodeDecodeError:
        raise GraphError("ไฟล์ %s ไม่ใช่ข้อความ UTF-8" % path, "not_utf8", None,
                         "File %s is not UTF-8 text" % path)
    return parse_graph(raw_lines, warnings)


def parse_graph(lines, warnings=None, *, max_n=None, max_m=None, warnings_en=None):
    """ตรวจและแปลงกราฟจากบรรทัดข้อความ (เช่น จาก str.splitlines()) กติกาเหมือน load_graph
    max_n / max_m: ขีดจำกัดจำนวนจุดยอด/เส้น (None = ไม่จำกัด) ตรวจทันทีหลังอ่านบรรทัดแรก
    warnings_en: list เสริมสำหรับ API เก็บคำเตือนภาษาอังกฤษคู่ขนานกับ warnings (ลำดับและจำนวนตรงกัน)
    """
    raw_lines = list(lines)
    if raw_lines and raw_lines[0].startswith("\ufeff"):
        raw_lines[0] = raw_lines[0][1:]

    def warn(message, message_en):
        if warnings_en is not None:
            warnings_en.append(message_en)
        if warnings is not None:
            warnings.append(message)
        else:
            print("คำเตือน: " + message, file=sys.stderr)

    rows = []   # (เลขบรรทัดจริง, [token, ...]) ไม่รวมบรรทัดว่าง/คอมเมนต์
    for line_no, line in enumerate(raw_lines, 1):
        text = line.split("#", 1)[0].strip()
        if text:
            rows.append((line_no, text.split()))

    if not rows:
        raise GraphError("ไฟล์ว่าง ไม่พบบรรทัด 'N M'", "empty_graph", None,
                         "The graph is empty: no 'N M' line found")

    line_no, tokens = rows[0]
    if len(tokens) != 2:
        raise GraphError("บรรทัด %d: บรรทัดแรกต้องเป็น 'N M'" % line_no, "bad_header", line_no,
                         "Line %d: the first line must be 'N M'" % line_no)
    n = _to_int(tokens[0], line_no, "N")
    m = _to_int(tokens[1], line_no, "M")
    if n < 1:
        raise GraphError("บรรทัด %d: N ต้องอย่างน้อย 1" % line_no, "n_too_small", line_no,
                         "Line %d: N must be at least 1" % line_no)
    if m < 0:
        raise GraphError("บรรทัด %d: M ต้องไม่ติดลบ" % line_no, "m_negative", line_no,
                         "Line %d: M must not be negative" % line_no)

    if max_n is not None and n > max_n:
        raise GraphError("N=%d เกินขีดจำกัด %d" % (n, max_n), "n_limit", None,
                         "N=%d exceeds the limit of %d" % (n, max_n))
    if max_m is not None and m > max_m:
        raise GraphError("M=%d เกินขีดจำกัด %d" % (m, max_m), "m_limit", None,
                         "M=%d exceeds the limit of %d" % (m, max_m))

    body = rows[1:]
    if len(body) != m:
        raise GraphError("จำนวนเส้นเชื่อมไม่ตรง: ระบุ M=%d แต่พบ %d บรรทัด" % (m, len(body)),
                         "edge_count_mismatch", None,
                         "Edge count mismatch: M=%d but found %d edge lines" % (m, len(body)))

    adj = {i: [] for i in range(n)}
    edges = []
    seen = {}   # (u, v) ที่ u < v -> เลขบรรทัดที่เจอครั้งแรก
    for line_no, tokens in body:
        if len(tokens) != 3:
            raise GraphError("บรรทัด %d: ต้องเป็น 'u v w'" % line_no, "bad_edge_line", line_no,
                             "Line %d: expected 'u v w'" % line_no)
        u = _to_int(tokens[0], line_no, "u")
        v = _to_int(tokens[1], line_no, "v")
        w = _to_number(tokens[2], line_no)
        if not (0 <= u < n and 0 <= v < n):
            raise GraphError("บรรทัด %d: จุดยอด %d หรือ %d อยู่นอกช่วง 0..%d" % (line_no, u, v, n - 1),
                             "vertex_out_of_range", line_no,
                             "Line %d: vertex %d or %d is outside 0..%d" % (line_no, u, v, n - 1))
        if w < 0:
            raise GraphError("บรรทัด %d: น้ำหนักติดลบ (%s) ไม่รองรับ" % (line_no, w), "negative_weight", line_no,
                             "Line %d: negative weight (%s) is not supported" % (line_no, w))
        if u == v:
            warn("บรรทัด %d: เส้นวนกลับจุดเดิม (%d %d) ถูกข้าม" % (line_no, u, v),
                 "Line %d: self-loop (%d %d) skipped" % (line_no, u, v))
            continue
        pair = (min(u, v), max(u, v))
        if pair in seen:
            warn("บรรทัด %d: เส้น (%d,%d) ซ้ำกับบรรทัด %d ถูกข้าม (u v กับ v u เป็นเส้นเดียวกัน)"
                 % (line_no, pair[0], pair[1], seen[pair]),
                 "Line %d: edge (%d,%d) duplicates line %d and was skipped (u v and v u are the same edge)"
                 % (line_no, pair[0], pair[1], seen[pair]))
            continue
        seen[pair] = line_no
        edges.append((pair[0], pair[1], w))
        adj[u].append((v, w))
        adj[v].append((u, w))

    for u in adj:
        adj[u].sort()   # เรียงเพื่อนบ้านตามเลขจุดยอด ทำให้ลำดับ DFS/BFS แน่นอน
    return n, adj, edges
