"""ส่วนเมนู/คำสั่ง/แสดงผล

วิธีใช้:
    python src/main.py                               เลือกไฟล์แล้วเปิดเมนู
    python src/main.py tests/test1.txt               เปิดเมนู
    python src/main.py tests/test1.txt dfs_bfs 0     DFS และ BFS เริ่มที่ 0
    python src/main.py tests/test1.txt dijkstra 0 4  Dijkstra จาก 0 ไป 4
    python src/main.py tests/test1.txt prim 0        Prim เริ่มที่ 0
    python src/main.py tests/test1.txt kruskal       Kruskal
"""
import glob
import os
import sys

from input_loader import GraphError, load_graph
from algorithms import bfs, dfs, dijkstra, kruskal, prim

# ให้แสดงภาษาไทยได้บน Windows (คอนโซลบางตัวไม่ใช่ UTF-8)
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

USAGE = __doc__


def fmt(x):
    return "%g" % x if isinstance(x, float) else str(x)


def fmt_edges(edges):
    if not edges:
        return "-"
    return ", ".join("(%d,%d) w=%s" % (u, v, fmt(w)) for u, v, w in edges)


def parse_vertex(text, n):
    try:
        v = int(text)
    except ValueError:
        raise GraphError("จุดยอด '%s' ต้องเป็นจำนวนเต็ม" % text, "vertex_not_integer", None,
                         "Vertex '%s' must be an integer" % text)
    if not 0 <= v < n:
        raise GraphError("จุดยอด %d อยู่นอกช่วง 0..%d" % (v, n - 1), "vertex_out_of_range", None,
                         "Vertex %d is outside 0..%d" % (v, n - 1))
    return v


# ---------- ส่วนแสดงผล ----------
def show_traversal(name, start, order, tree_edges, n):
    print("\n=== %s (เริ่มที่ %d) ===" % (name, start))
    print("ลำดับเยี่ยมชม (%d จุด): %s" % (len(order), " -> ".join(map(str, order))))
    print("เส้นเชื่อมของต้นไม้ (%d เส้น): %s" % (len(tree_edges), fmt_edges(tree_edges)))
    if len(order) < n:
        print("หมายเหตุ: ไปไม่ถึง %d จุด (กราฟไม่เชื่อมต่อ)" % (n - len(order)))


def show_path(src, dst, path, total):
    print("\n=== Dijkstra (จาก %d ไป %d) ===" % (src, dst))
    if not path:
        print("ไม่มีเส้นทางจาก %d ไป %d (อยู่คนละส่วนของกราฟ)" % (src, dst))
    else:
        print("เส้นทาง: %s" % " -> ".join(map(str, path)))
        print("น้ำหนักรวมน้อยที่สุด: %s" % fmt(total))


def show_mst(name, start, mst, total, n):
    title = "%s (เริ่มที่ %d)" % (name, start) if start is not None else name
    print("\n=== %s ===" % title)
    print("เส้นเชื่อมของ MST (%d เส้น): %s" % (len(mst), fmt_edges(mst)))
    print("น้ำหนักรวม: %s" % fmt(total))
    if len(mst) < n - 1:
        if name == "Prim":
            print("หมายเหตุ: กราฟไม่เชื่อมต่อ Prim ได้เฉพาะส่วนที่เชื่อมกับจุดเริ่มต้น (%d จาก %d จุด)"
                  % (len(mst) + 1, n))
        else:
            print("หมายเหตุ: กราฟไม่เชื่อมต่อ ผลที่ได้คือ Minimum Spanning Forest (%d ส่วน)" % (n - len(mst)))


# ---------- ส่วนสั่งงาน ----------
def run_algorithm(n, adj, edges, name, args):
    name = name.lower()
    if name == "dfs_bfs":
        if len(args) < 1:
            raise GraphError("dfs_bfs ต้องระบุจุดเริ่มต้น")
        s = parse_vertex(args[0], n)
        show_traversal("DFS", s, *dfs(adj, s), n)
        show_traversal("BFS", s, *bfs(adj, s), n)
    elif name == "dijkstra":
        if len(args) < 2:
            raise GraphError("dijkstra ต้องระบุต้นทางและปลายทาง")
        src, dst = parse_vertex(args[0], n), parse_vertex(args[1], n)
        show_path(src, dst, *dijkstra(n, adj, src, dst))
    elif name == "prim":
        if len(args) < 1:
            raise GraphError("prim ต้องระบุจุดเริ่มต้น")
        s = parse_vertex(args[0], n)
        show_mst("Prim", s, *prim(n, adj, s), n)
    elif name == "kruskal":
        show_mst("Kruskal", None, *kruskal(n, edges), n)
    else:
        raise GraphError("ไม่รู้จักอัลกอริทึม '%s' (ใช้ได้: dfs_bfs, dijkstra, prim, kruskal)" % name)


def menu(n, adj, edges):
    print("\nกราฟ: %d จุดยอด %d เส้นเชื่อม" % (n, len(edges)))
    while True:
        print("\n1.DFS+BFS  2.Dijkstra  3.Prim  4.Kruskal  0.ออก")
        choice = input("เลือก: ").strip()
        try:
            if choice == "0":
                break
            elif choice == "1":
                run_algorithm(n, adj, edges, "dfs_bfs", [input("จุดเริ่ม: ").strip()])
            elif choice == "2":
                run_algorithm(n, adj, edges, "dijkstra",
                              [input("ต้นทาง: ").strip(), input("ปลายทาง: ").strip()])
            elif choice == "3":
                run_algorithm(n, adj, edges, "prim", [input("จุดเริ่ม: ").strip()])
            elif choice == "4":
                run_algorithm(n, adj, edges, "kruskal", [])
            else:
                print("เมนูไม่ถูกต้อง")
        except GraphError as e:
            print("ข้อผิดพลาด: %s" % e)


def choose_file():
    """ไม่ได้ระบุไฟล์ (เช่น กดปุ่ม Run ใน VS Code): ให้เลือกจากโฟลเดอร์ tests"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    files = sorted(glob.glob(os.path.join(root, "tests", "test*.txt")))
    files = [f for f in files if "_bad" not in os.path.basename(f)]
    print("เลือกไฟล์กราฟ (หรือพิมพ์พาธเอง):")
    for i, f in enumerate(files, 1):
        print("  %d) tests/%s" % (i, os.path.basename(f)))
    choice = input("เลือก [1]: ").strip() or "1"
    if choice.isdigit() and 1 <= int(choice) <= len(files):
        return files[int(choice) - 1]
    return choice


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("-h", "--help"):
        print(USAGE)
        return 0
    try:
        path = argv[0] if argv else choose_file()
        n, adj, edges = load_graph(path)
        if len(argv) >= 2:
            run_algorithm(n, adj, edges, argv[1], argv[2:])
        else:
            menu(n, adj, edges)
    except GraphError as e:
        print("ข้อผิดพลาด: %s" % e, file=sys.stderr)
        return 2
    except (EOFError, KeyboardInterrupt):
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
