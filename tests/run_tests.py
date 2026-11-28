"""ชุดทดสอบ: รัน  python tests/run_tests.py  (ควรขึ้น 'ผ่านทั้งหมด')

แต่ละกรณีมี ข้อมูลนำเข้า / อัลกอริทึมที่ทดสอบ / ผลที่คาดหวัง
นอกจากนี้ตรวจเทียบกับวิธีอิสระที่เขียนเฉพาะในไฟล์นี้ (Bellman-Ford และ brute force)
"""
import glob
import json
import os
import random
import sys
from itertools import combinations

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.setrecursionlimit(200)   # ตั้งต่ำโดยตั้งใจ เพื่อพิสูจน์ว่า DFS ไม่ใช้ recursion

from input_loader import GraphError, load_graph, parse_graph
from algorithms import bfs, dfs, dijkstra, kruskal, prim


def T(name):
    return os.path.join(HERE, name)


def path_str(p):
    return "->".join(map(str, p))


# ---------- ตัวตรวจอิสระ ----------
def bellman_ford(n, edges, s):
    d = [float("inf")] * n
    d[s] = 0
    for _ in range(n - 1):
        for u, v, w in edges:
            d[v] = min(d[v], d[u] + w)
            d[u] = min(d[u], d[v] + w)
    return d


def count_components(n, edges):
    comp = list(range(n))

    def find(x):
        while comp[x] != x:
            x = comp[x]
        return x
    for u, v, _ in edges:
        comp[find(u)] = find(v)
    return len({find(v) for v in range(n)})


def brute_force_mst(n, edges):
    k = n - count_components(n, edges)
    best = None
    for subset in combinations(edges, k):
        comp = list(range(n))

        def find(x):
            while comp[x] != x:
                x = comp[x]
            return x
        ok = True
        for u, v, _ in subset:
            a, b = find(u), find(v)
            if a == b:
                ok = False
                break
            comp[a] = b
        if ok:
            w = sum(e[2] for e in subset)
            if best is None or w < best:
                best = w
    return best


# ---------- กรณีทดสอบ ----------
def t1():
    n, adj, edges = load_graph(T("test1.txt"))
    path, total = dijkstra(n, adj, 0, 4)
    return "เส้นทาง %s น้ำหนัก %s" % (path_str(path), total), path == [0, 1, 2, 4] and total == 6


def t1b():
    n, adj, edges = load_graph(T("test1.txt"))
    pm, pt = prim(n, adj, 0)
    km, kt = kruskal(n, edges)
    ok = pt == 8 and kt == 8 and len(pm) == 4 and {(u, v) for u, v, _ in km} == {(1, 2), (0, 1), (3, 4), (2, 4)}
    return "Prim=%s Kruskal=%s" % (pt, kt), ok


def t1c():
    n, adj, edges = load_graph(T("test1.txt"))
    do, de = dfs(adj, 0)
    bo, be = bfs(adj, 0)
    ok = len(do) == 5 and len(bo) == 5 and len(de) == 4 and len(be) == 4
    return "DFS=%s BFS=%s ต้นไม้ %d/%d เส้น" % (do, bo, len(de), len(be)), ok


def t2():
    n, adj, edges = load_graph(T("test2.txt"))
    path, total = dijkstra(n, adj, 0, 3)
    _, pt = prim(n, adj, 0)
    _, kt = kruskal(n, edges)
    return "Dijkstra 0->3 = %s (%s) MST Prim=%s Kruskal=%s" % (total, path_str(path), pt, kt), \
        total == 5 and pt == 5 and kt == 5


def t3():
    n, adj, edges = load_graph(T("test3.txt"))
    path, total = dijkstra(n, adj, 0, 3)
    do, _ = dfs(adj, 0)
    bo, _ = bfs(adj, 0)
    _, kt = kruskal(n, edges)
    return "กราฟเส้นตรง: Dijkstra=%s DFS=%s BFS=%s MST=%s" % (total, do, bo, kt), \
        total == 9 and do == [0, 1, 2, 3] and bo == [0, 1, 2, 3] and kt == 9


def t4():
    n, adj, edges = load_graph(T("test4.txt"))
    path, total = dijkstra(n, adj, 0, 4)
    do, _ = dfs(adj, 0)
    km, kt = kruskal(n, edges)
    pm, pt = prim(n, adj, 0)
    ok = path == [] and total is None and len(do) == 3 and kt == 9 and len(km) == 3 and pt == 5
    return "ไม่เชื่อมต่อ: Dijkstra 0->4 ไปไม่ถึง, DFS ถึง %d/5 จุด, Kruskal(forest)=%s, Prim(0)=%s" % (len(do), kt, pt), ok


def t5():
    warns = []
    n, adj, edges = load_graph(T("test5.txt"), warnings=warns)
    path, total = dijkstra(n, adj, 0, 2)
    _, kt = kruskal(n, edges)
    ok = len(warns) == 2 and len(edges) == 3 and total == 5 and kt == 5
    return "เส้นวนกลับ+เส้นซ้ำถูกข้าม (คำเตือน %d รายการ) เหลือ %d เส้น Dijkstra 0->2=%s MST=%s" % (
        len(warns), len(edges), total, kt), ok


def t6():
    n, adj, edges = load_graph(T("test6.txt"))
    _, pt = prim(n, adj, 0)
    km, kt = kruskal(n, edges)
    path, total = dijkstra(n, adj, 0, 2)
    ok = pt == 6 and kt == 6 and len(km) == 3 and total == 4
    return "วงกลมน้ำหนักเท่ากัน: MST Prim=%s Kruskal=%s Dijkstra 0->2=%s" % (pt, kt, total), ok


def t7():
    n, adj, edges = load_graph(T("test7.txt"))
    do, de = dfs(adj, 0)
    bo, be = bfs(adj, 0)
    path, total = dijkstra(n, adj, 0, 0)
    pm, pt = prim(n, adj, 0)
    km, kt = kruskal(n, edges)
    ok = do == [0] and bo == [0] and de == [] and path == [0] and total == 0 and pt == 0 and kt == 0
    return "N=1 M=0: DFS=%s BFS=%s Dijkstra 0->0=%s MST=%s" % (do, bo, total, kt), ok


def bad(name, keyword):
    def run():
        try:
            load_graph(T(name))
        except GraphError as e:
            return "ปฏิเสธ: %s" % e, keyword in str(e)
        return "ไม่ปฏิเสธ (ผิด)", False
    return run


def t12():
    n = 20000
    adj = {i: [] for i in range(n)}
    edges = []
    for i in range(n - 1):
        adj[i].append((i + 1, 1))
        adj[i + 1].append((i, 1))
        edges.append((i, i + 1, 1))
    do, _ = dfs(adj, 0)
    path, total = dijkstra(n, adj, 0, n - 1)
    return "N=%d: DFS เยี่ยม %d จุด (recursion limit=200) Dijkstra=%s" % (n, len(do), total), \
        len(do) == n and total == n - 1


def t13(trials=300):
    rng = random.Random(113)
    wrong = 0
    for _ in range(trials):
        n = rng.randint(1, 7)
        p = rng.choice([0.2, 0.4, 0.7])
        edges = [(u, v, rng.randint(0, 9)) for u in range(n) for v in range(u + 1, n) if rng.random() < p]
        adj = {i: [] for i in range(n)}
        for u, v, w in edges:
            adj[u].append((v, w))
            adj[v].append((u, w))
        for u in adj:
            adj[u].sort()
        s = rng.randrange(n)
        ref = bellman_ford(n, edges, s)
        for t in range(n):
            path, total = dijkstra(n, adj, s, t)
            if (total is None) != (ref[t] == float("inf")) or (total is not None and total != ref[t]):
                wrong += 1
        best = brute_force_mst(n, edges)
        if kruskal(n, edges)[1] != best:
            wrong += 1
        # Prim ครอบคลุมเฉพาะส่วนของ s เทียบกับ Kruskal ที่ตัดกราฟเหลือส่วนนั้น
        comp = set(dfs(adj, s)[0])
        sub = [e for e in edges if e[0] in comp]
        expected_prim = brute_force_mst(n, sub) if sub else 0
        if prim(n, adj, s)[1] != expected_prim:
            wrong += 1
        if len(dfs(adj, s)[0]) != len(bfs(adj, s)[0]):
            wrong += 1
    return "สุ่ม %d กราฟ (N<=7) เทียบ Bellman-Ford และ brute force: ผิด %d ครั้ง" % (trials, wrong), wrong == 0


# ---------- T16-T19: trace hook และ parse_graph ----------
STATE_KEYS = {
    "dfs": {"stack", "visited", "order", "tree_edges"},
    "bfs": {"queue", "visited", "order", "tree_edges"},
    "dijkstra": {"dist", "parent", "heap", "settled"},
    "prim": {"in_tree", "heap", "mst", "total"},
    "kruskal": {"edges", "decisions", "components", "mst", "total"},
}


def valid_graph_files():
    return sorted(f for f in glob.glob(os.path.join(HERE, "test*.txt")) if "_bad" not in os.path.basename(f))


def graph_corpus():
    """กราฟจากไฟล์ที่ถูกต้องทุกไฟล์ + กราฟสุ่มแบบเดียวกับ T15 (300 กราฟ)"""
    graphs = [load_graph(f, []) for f in valid_graph_files()]
    rng = random.Random(113)
    for _ in range(300):
        n = rng.randint(1, 7)
        p = rng.choice([0.2, 0.4, 0.7])
        edges = [(u, v, rng.randint(0, 9)) for u in range(n) for v in range(u + 1, n) if rng.random() < p]
        adj = {i: [] for i in range(n)}
        for u, v, w in edges:
            adj[u].append((v, w))
            adj[v].append((u, w))
        for u in adj:
            adj[u].sort()
        graphs.append((n, adj, edges))
    return graphs


def runs_for(n, adj, edges, rng):
    """(ชื่อ, ฟังก์ชันที่รับ trace) ของทุกอัลกอริทึมกับหลายจุดเริ่ม/ปลายทาง"""
    pts = sorted({0, n - 1, rng.randrange(n), rng.randrange(n)})
    out = []
    for s in pts:
        out.append(("dfs", lambda tr, s=s: dfs(adj, s, trace=tr)))
        out.append(("bfs", lambda tr, s=s: bfs(adj, s, trace=tr)))
        out.append(("prim", lambda tr, s=s: prim(n, adj, s, trace=tr)))
        for d in pts:
            out.append(("dijkstra", lambda tr, s=s, d=d: dijkstra(n, adj, s, d, trace=tr)))
    out.append(("kruskal", lambda tr: kruskal(n, edges, trace=tr)))
    return out


def result_of(name, ret):
    if name in ("dfs", "bfs"):
        return {"order": ret[0], "tree_edges": [list(e) for e in ret[1]]}
    if name == "dijkstra":
        return {"path": ret[0], "total": ret[1]}
    return {"mst": [list(e) for e in ret[0]], "total": ret[1]}


def t16():
    rng = random.Random(16)
    checked = bad_count = 0
    for n, adj, edges in graph_corpus():
        for name, fn in runs_for(n, adj, edges, rng):
            events, frozen = [], []

            def cb(ev):
                events.append(ev)
                frozen.append(json.dumps(ev, allow_nan=False))
            plain = fn(None)
            traced = fn(cb)
            checked += 1
            ok = plain == traced
            done = events[-1]
            res = done["result"]
            want = result_of(name, plain)
            ok = ok and all(res[k] == v for k, v in want.items())
            # เปลี่ยนรูปไม่ได้: serialize ซ้ำหลังรันจบต้องได้ข้อความเดิม และ json ใช้ได้ (ไม่มี inf/NaN)
            ok = ok and [json.dumps(e, allow_nan=False) for e in events] == frozen
            bad_count += not ok
    return "trace=None เทียบ trace จริง %d การรัน (ทุกไฟล์ + สุ่ม 300 กราฟ): ผิด %d" % (checked, bad_count), bad_count == 0


def t17():
    problems = []

    def collect(fn):
        ev = []
        ret = fn(ev.append)
        return ev, ret

    rng = random.Random(17)
    for n, adj, edges in graph_corpus():
        for name, fn in runs_for(n, adj, edges, rng):
            ev, ret = collect(fn)
            if not all({"type", "focus", "state"} <= set(e) for e in ev):
                problems.append(name + ": ขาด type/focus/state")
            if any(set(e["state"]) != STATE_KEYS[name] for e in ev):
                problems.append(name + ": state key ไม่ตรง")
            if ev[0]["type"] != "init" or ev[-1]["type"] != "done" or sum(e["type"] == "done" for e in ev) != 1:
                problems.append(name + ": init/done ผิด")
            if name == "prim" and [e["focus"]["edge"] for e in ev if e["type"] == "add"] != [list(e) for e in ret[0]]:
                problems.append("prim: add != mst")
            if name == "kruskal" and [e["focus"]["edge"] for e in ev if e["type"] == "accept"] != [list(e) for e in ret[0]]:
                problems.append("kruskal: accept != mst")
            if name == "dfs" and [e["focus"]["node"] for e in ev if e["type"] == "visit"] != ret[0]:
                problems.append("dfs: visit != order")
            if name == "dijkstra":
                last = ev[-1]["state"]
                if ret[1] is not None:
                    dst = ret[0][-1]
                    if last["dist"][dst] != ret[1] or dst not in last["settled"]:
                        problems.append("dijkstra: dist/settled ไม่สอดคล้อง")
                if any(last["dist"][v] is None for v in last["settled"]):
                    problems.append("dijkstra: settled แต่ dist ว่าง")
    n, adj, edges = load_graph(T("test4.txt"))
    r = collect(lambda tr: prim(n, adj, 0, trace=tr))[0][-1]["result"]
    if not (r["reached"] == [0, 1, 2] and r["unreached"] == [3, 4] and r["complete"] is False
            and r["stopped"] == "heap_empty" and r["total"] == 5):
        problems.append("prim test4 start 0")
    r = collect(lambda tr: prim(n, adj, 3, trace=tr))[0][-1]["result"]
    if r["total"] != 4:
        problems.append("prim test4 start 3")
    r = collect(lambda tr: kruskal(n, edges, trace=tr))[0][-1]["result"]
    if not (r["total"] == 9 and r["is_forest"] is True and r["components"] == 2):
        problems.append("kruskal test4")
    n, adj, edges = load_graph(T("test1.txt"))
    r = collect(lambda tr: kruskal(n, edges, trace=tr))[0][-1]["result"]
    if len(r["unexamined"]) != 2:
        problems.append("kruskal test1 unexamined")
    return "schema/state key/replay ทุกอัลกอริทึม + กรณีกราฟไม่เชื่อมต่อ: ปัญหา %d %s" % (len(problems), problems[:3]), not problems


class Boom(Exception):
    pass


def t18():
    n, adj, edges = load_graph(T("test1.txt"))
    runs = {
        "dfs": lambda tr: dfs(adj, 0, trace=tr),
        "bfs": lambda tr: bfs(adj, 0, trace=tr),
        "dijkstra": lambda tr: dijkstra(n, adj, 0, 4, trace=tr),
        "prim": lambda tr: prim(n, adj, 0, trace=tr),
        "kruskal": lambda tr: kruskal(n, edges, trace=tr),
    }
    wrong = 0
    for name, fn in runs.items():
        original = fn(None)
        for k in (0, 1, 3):
            count = [0]

            def cb(ev):
                if count[0] == k:
                    raise Boom()
                count[0] += 1
            try:
                fn(cb)
                wrong += 1          # ต้องโยนออกมา
            except Boom:
                pass
            if fn(None) != original:
                wrong += 1
    return "callback โยน exception กลางทาง 5 อัลกอริทึม: ลอดออกมาครบ ผลรันถัดไปไม่เพี้ยน (ผิด %d)" % wrong, wrong == 0


def t19():
    wrong = []
    files = sorted(glob.glob(os.path.join(HERE, "test*.txt")))
    for f in files:
        w1, w2 = [], []
        try:
            a = load_graph(f, w1)
        except GraphError as e:
            a = ("ERR", str(e))
        with open(f, encoding="utf-8-sig") as fh:
            text = fh.read()
        try:
            b = parse_graph(text.splitlines(), w2)
        except GraphError as e:
            b = ("ERR", str(e))
        if a != b or w1 != w2:
            wrong.append(os.path.basename(f))
    # BOM นำหน้าบรรทัดแรก
    if parse_graph(["\ufeff2 1", "0 1 5"])[0] != 2:
        wrong.append("bom")

    def rejects(lines, keyword, **kw):
        try:
            parse_graph(lines, **kw)
        except GraphError as e:
            return keyword in str(e)
        return False
    if not rejects(["5 0"], "N=5 เกินขีดจำกัด 3", max_n=3):
        wrong.append("max_n")
    if not rejects(["3 4"], "M=4 เกินขีดจำกัด 3", max_m=3):
        wrong.append("max_m")
    import time
    t0 = time.perf_counter()
    ok_fast = rejects(["1000000000 0"], "เกินขีดจำกัด 30", max_n=30)
    if not ok_fast or time.perf_counter() - t0 > 0.5:
        wrong.append("header ใหญ่ไม่ถูกปฏิเสธทันที")
    if parse_graph(["3 0"], max_n=3, max_m=0)[0] != 3:
        wrong.append("ขีดจำกัดพอดีต้องผ่าน")
    return "load_graph เทียบ parse_graph %d ไฟล์ + max_n/max_m: ผิด %s" % (len(files), wrong or 0), not wrong


CASES = [
    ("T1", "test1.txt", "Dijkstra 0->4", t1),
    ("T2", "test1.txt", "Prim, Kruskal", t1b),
    ("T3", "test1.txt", "DFS, BFS", t1c),
    ("T4", "test2.txt", "Dijkstra, Prim, Kruskal", t2),
    ("T5", "test3.txt", "ทุกอัลกอริทึม (กราฟเส้นตรง)", t3),
    ("T6", "test4.txt", "ทุกอัลกอริทึม (กราฟไม่เชื่อมต่อ)", t4),
    ("T7", "test5.txt", "ตัวอ่านไฟล์ (เส้นวนกลับ/เส้นซ้ำ) + Dijkstra, Kruskal", t5),
    ("T8", "test6.txt", "Prim, Kruskal, Dijkstra (วงกลมน้ำหนักเท่ากัน)", t6),
    ("T9", "test7.txt", "ทุกอัลกอริทึม (N=1, M=0)", t7),
    ("T10", "test8_bad_range.txt", "ตัวอ่านไฟล์ (จุดยอดนอกช่วง)", bad("test8_bad_range.txt", "นอกช่วง")),
    ("T11", "test9_bad_count.txt", "ตัวอ่านไฟล์ (จำนวนบรรทัดไม่ตรง M)", bad("test9_bad_count.txt", "ไม่ตรง")),
    ("T12", "test10_bad_negative.txt", "ตัวอ่านไฟล์ (น้ำหนักติดลบ)", bad("test10_bad_negative.txt", "ติดลบ")),
    ("T13", "test11_bad_number.txt", "ตัวอ่านไฟล์ (น้ำหนักไม่ใช่ตัวเลข)", bad("test11_bad_number.txt", "ไม่ใช่ตัวเลข")),
    ("T14", "สร้างในโค้ด (N=20000)", "DFS, Dijkstra (กราฟลึก)", t12),
    ("T15", "สุ่ม 300 กราฟ", "ทุกอัลกอริทึม เทียบตัวตรวจอิสระ", t13),
    ("T16", "ทุกไฟล์ + สุ่ม 300 กราฟ", "trace: ผลเท่ากับ trace=None, event ไม่เปลี่ยนรูป", t16),
    ("T17", "ทุกไฟล์ + สุ่ม 300 กราฟ", "trace: schema, state key, replay", t17),
    ("T18", "test1.txt", "trace: exception จาก callback ลอดออกมา", t18),
    ("T19", "tests/test*.txt", "parse_graph เทียบ load_graph, max_n/max_m", t19),
]


def main():
    failed = 0
    for cid, f, algo, fn in CASES:
        actual, ok = fn()
        failed += not ok
        print("[%s] %-4s %-24s %-48s %s" % ("ผ่าน" if ok else "ไม่ผ่าน", cid, f, algo, actual))
    print("\n" + ("ผ่านทั้งหมด %d กรณี" % len(CASES) if not failed else "ไม่ผ่าน %d กรณี" % failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
