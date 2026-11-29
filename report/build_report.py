"""สร้างรายงาน PDF:  python report/build_report.py  (ต้องติดตั้ง weasyprint)
ผลทดสอบและตัวอย่างผลรันในรายงานมาจากการรันโปรแกรมจริงทุกครั้งที่สร้าง"""
import html
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from run_tests import CASES
from input_loader import load_graph
from algorithms import dijkstra, kruskal

e = html.escape


def run_main(*args):
    out = subprocess.run([sys.executable, os.path.join(ROOT, "src", "main.py")] + list(args),
                         capture_output=True, text=True, encoding="utf-8")
    return (out.stdout + out.stderr).strip()


def svg(n, edges, highlight, title):
    pos = {0: (60, 100), 1: (170, 40), 2: (170, 160), 3: (300, 40), 4: (300, 160)}
    hl = {frozenset(p) for p in highlight}
    o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 200" width="360" height="200" font-family="Loma, sans-serif">']
    o.append('<text x="8" y="16" font-size="12" font-weight="bold">%s</text>' % e(title))
    for u, v, w in edges:
        (x1, y1), (x2, y2) = pos[u], pos[v]
        on = frozenset((u, v)) in hl
        o.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="%d"/>'
                 % (x1, y1, x2, y2, "#d9480f" if on else "#aaa", 5 if on else 2))
        o.append('<text x="%d" y="%d" font-size="12" text-anchor="middle" fill="#333" stroke="#fff" stroke-width="3" paint-order="stroke">%s</text>'
                 % ((x1 + x2) / 2, (y1 + y2) / 2 + 4, w))
    for v, (x, y) in pos.items():
        o.append('<circle cx="%d" cy="%d" r="15" fill="#fff" stroke="#444" stroke-width="2"/>' % (x, y))
        o.append('<text x="%d" y="%d" font-size="13" font-weight="bold" text-anchor="middle">%d</text>' % (x, y + 5, v))
    o.append("</svg>")
    return "\n".join(o)


n, adj, edges = load_graph(os.path.join(ROOT, "tests", "test1.txt"))
path, _ = dijkstra(n, adj, 0, 4)
mst, _ = kruskal(n, edges)
fig1 = svg(n, edges, list(zip(path, path[1:])), "Dijkstra 0 → 4 (total weight 6)")
fig2 = svg(n, edges, [(u, v) for u, v, _ in mst], "MST (total weight 8)")

rows, passed = "", 0
for cid, f, algo, fn in CASES:
    actual, ok = fn()
    passed += ok
    rows += "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td class='%s'>%s</td></tr>" % (
        cid, e(f), e(algo), e(actual), "ok" if ok else "bad", "ผ่าน" if ok else "ไม่ผ่าน")

sample = "\n\n".join([run_main("tests/test1.txt", "dfs_bfs", "0"),
                      run_main("tests/test1.txt", "dijkstra", "0", "4"),
                      run_main("tests/test1.txt", "prim", "0"),
                      run_main("tests/test1.txt", "kruskal")])
special = "\n\n".join([run_main("tests/test4.txt", "dijkstra", "0", "4"),
                       run_main("tests/test4.txt", "kruskal"),
                       run_main("tests/test5.txt", "kruskal"),
                       run_main("tests/test8_bad_range.txt", "kruskal")])

PAGE = """<!doctype html><html lang="th"><head><meta charset="utf-8"><style>
@page { size: A4; margin: 18mm 17mm; @bottom-center { content: counter(page); font-size: 9pt; color:#777 } }
body { font-family: 'Loma','Garuda',sans-serif; font-size: 10pt; line-height: 1.55; color:#222 }
h1 { font-size: 18pt; margin: 0 0 1mm } h2 { font-size: 12.5pt; margin: 5mm 0 1.5mm; border-bottom: 1.5px solid #1c7ed6; padding-bottom: 1mm }
h3 { font-size: 10.5pt; margin: 3mm 0 1mm } p { margin: 1mm 0 }
.sub { color:#555; margin-bottom: 3mm }
table { border-collapse: collapse; width: 100%%; font-size: 8.6pt; margin: 2mm 0 } td,th { border: .6px solid #bbb; padding: 1.2mm 1.8mm; vertical-align: top } th { background:#edf2fb }
td.ok { color:#2b8a3e; font-weight:bold } td.bad { color:#c92a2a; font-weight:bold }
pre { font-family: 'DejaVu Sans Mono', 'Loma', monospace; font-size: 7.8pt; background:#f4f6fa; padding: 2mm; border-left: 3px solid #1c7ed6; white-space: pre-wrap; line-height:1.35 }
pre.th { font-family: 'Loma', monospace } .two { display:flex; gap:4mm } .two>div { flex:1 } svg { width:100%%; height:auto }
</style></head><body>
<h1>โปรแกรมวางเส้นทางส่งอาหารด้วยอัลกอริทึมกราฟ</h1>
<div class="sub">รายงานโครงงาน CSS113 (งานกลุ่ม 15 คะแนน)<br>
69090500410 Natthaphong Phailom &nbsp;|&nbsp; 69090500423 Puriban Iamsaard &nbsp;|&nbsp; 69090500435 Nattapat Wichayapinyo</div>

<h2>1. ภาพรวมและขอบเขต</h2>
<p>โครงงานนี้พัฒนาโปรแกรมบรรทัดคำสั่งด้วย Python ที่อ่านกราฟไม่มีทิศทางแบบมีน้ำหนักจากไฟล์ข้อความ แล้วประมวลผลด้วย DFS, BFS, Dijkstra, Prim และ Kruskal
ที่เขียนเองทั้งหมด โดยตีความกราฟเป็นโจทย์วางเส้นทางส่งอาหาร: จุดยอดคือจุดรับ/ส่งอาหาร เส้นเชื่อมคือเส้นทางระหว่างจุด และน้ำหนักคือระยะทางหรือเวลา
Dijkstra หาเส้นทางส่งที่เร็วที่สุดจากร้านไปยังลูกค้า MST (Prim/Kruskal) หาชุดเส้นทางที่เชื่อมทุกจุดด้วยต้นทุนรวมต่ำสุด และ DFS/BFS ใช้สำรวจว่าจากจุดหนึ่งไปถึงจุดใดได้บ้าง
ข้อมูลทดสอบเป็นกราฟตัวอย่างเพื่อตรวจสอบความถูกต้องของอัลกอริทึม ไม่ใช่ข้อมูลถนนจริง</p>
<p>ข้อกำหนดของข้อมูล: กราฟไม่มีทิศทาง มีน้ำหนักบนเส้นเชื่อม จุดยอดเลข 0..N-1 ไม่มีเส้นวนกลับจุดเดิมและไม่มีเส้นซ้ำ (<code>u v</code> กับ <code>v u</code> เป็นเส้นเดียวกัน)</p>

<h2>2. สมาชิกและการแบ่งงาน</h2>
<table><tr><th>รหัส</th><th>ชื่อ</th><th>หน้าที่</th></tr>
<tr><td>69090500410</td><td>Natthaphong Phailom</td><td>ส่วนรับข้อมูล (<code>input_loader.py</code>), README</td></tr>
<tr><td>69090500423</td><td>Puriban Iamsaard (ตัวแทนกลุ่ม)</td><td>Prim, Kruskal, Union-Find, เมนู/แสดงผล (<code>main.py</code>), รวบรวมไฟล์ส่ง</td></tr>
<tr><td>69090500435</td><td>Nattapat Wichayapinyo</td><td>DFS, BFS, Dijkstra, ชุดทดสอบ, รายงาน</td></tr></table>

<h2>3. การออกแบบและโครงสร้างข้อมูล</h2>
<p>โปรแกรมแบ่งเป็น 3 ส่วนตามโจทย์: <b>รับข้อมูล</b> (<code>src/input_loader.py</code> อ่านไฟล์และตรวจความถูกต้อง) → <b>ประมวลผล</b> (<code>src/algorithms.py</code> ฟังก์ชันอัลกอริทึมที่ไม่พิมพ์อะไรเอง คืนเฉพาะผลลัพธ์) →
<b>แสดงผล</b> (<code>src/main.py</code> เมนู คำสั่ง และการจัดรูปแบบผลลัพธ์) การแยกส่วนทำให้ทดสอบอัลกอริทึมแยกจากการแสดงผลได้ (ชุดทดสอบเรียกฟังก์ชันใน <code>algorithms.py</code> โดยตรง)</p>
<table><tr><th>โครงสร้างข้อมูล</th><th>ใช้ที่</th><th>เหตุผลที่เลือก</th></tr>
<tr><td>Adjacency list (dict: จุดยอด → [(เพื่อนบ้าน, w)] เรียงตามเลขเพื่อนบ้าน)</td><td>ทุกอัลกอริทึม</td><td>ใช้หน่วยความจำ O(V+E) เหมาะกับกราฟเบาบาง และการเรียงทำให้ลำดับ DFS/BFS แน่นอนทุกครั้ง</td></tr>
<tr><td>Stack (list)</td><td>DFS</td><td>แทน recursion จึงไม่ล้นเมื่อกราฟลึก (ทดสอบ N=20000 ที่ recursion limit 200)</td></tr>
<tr><td>Queue (deque)</td><td>BFS</td><td>เข้าก่อนออกก่อน ไล่สำรวจเป็นระดับ</td></tr>
<tr><td>Priority Queue (heapq)</td><td>Dijkstra, Prim</td><td>ดึงรายการน้ำหนักน้อยสุดใน O(log E) = O(log V) ใช้ lazy deletion (ข้ามรายการเก่า) แทนการลดค่าในกอง</td></tr>
<tr><td>Union-Find (path compression + union by size)</td><td>Kruskal</td><td>ตรวจว่าเส้นใหม่ทำให้เกิดวงกลมหรือไม่ ใช้เวลาเฉลี่ยต่อครั้งเป็น α(V) (เติบโตช้ามาก เกือบ O(1))</td></tr>
<tr><td>รายการเส้น [(u, v, w)] เรียงตามน้ำหนัก</td><td>Kruskal</td><td>เสมอกันเรียงตาม (u, v) ให้ผลแน่นอน</td></tr></table>

<h2>4. อัลกอริทึม</h2>
<p>ในตารางนี้ V = จำนวนจุดยอด (N ในไฟล์) และ E = จำนวนเส้นเชื่อม (M ในไฟล์) ค่าเป็นกรณีเลวร้ายสุดของโค้ดจริง ตัวอ่านไฟล์ตัดเส้นวนกลับจุดเดิมและเส้นซ้ำ จึงได้ E ≤ V(V−1)/2 และ log E ≤ 2 log V "พื้นที่เสริม" ไม่รวมกราฟ adjacency list ที่ใช้ O(V+E)</p>
<table><tr><th>อัลกอริทึม</th><th>แนวคิด</th><th>เวลา</th><th>พื้นที่เสริม</th></tr>
<tr><td>DFS</td><td>pop จุดจาก stack ถ้ายังไม่เคยเยี่ยมให้เยี่ยมและบันทึกเส้นจากจุดพ่อ แล้ว push เพื่อนบ้านแบบกลับด้านเพื่อให้ได้ลำดับเดียวกับ DFS แบบ recursive</td><td>O(V+E)</td><td>O(V+E) (stack มีรายการซ้ำของจุดเดียวกันได้ จึงถึง O(E))</td></tr>
<tr><td>BFS</td><td>เข้าคิวพร้อมทำเครื่องหมายตอนค้นพบ บันทึกเส้นต้นไม้ตอนค้นพบจุดใหม่</td><td>O(V+E)</td><td>O(V)</td></tr>
<tr><td>Dijkstra</td><td>ดึงจุดที่ระยะน้อยสุดจากกอง ปรับระยะเพื่อนบ้าน (relax) และหยุดเมื่อถึงปลายทาง ไปไม่ถึงจะรายงานว่าไม่มีเส้นทาง</td><td>O((V+E) log V)</td><td>O(V+E) (กองมีรายการเก่าค้างได้ถึง O(E))</td></tr>
<tr><td>Prim</td><td>เริ่มจากจุดที่ระบุ เก็บเส้นที่ออกจากต้นไม้ในกอง เลือกเส้นถูกสุดที่ไปจุดใหม่ และข้ามเส้นที่ปลายทางอยู่ในต้นไม้แล้ว</td><td>O(E log V) (เฉพาะเส้นในส่วนที่เชื่อมกับจุดเริ่มต้น)</td><td>O(V+E)</td></tr>
<tr><td>Kruskal</td><td>เรียงเส้นตามน้ำหนัก เลือกเส้นที่ Union-Find ระบุว่าเชื่อมคนละชุด หยุดเมื่อครบ V−1 เส้น</td><td>O(V + E log E) ซึ่งเขียนเป็นขอบเขตบน O(V + E log V) ได้ เพราะ E ≤ V² ทำให้ E log E ≤ 2E log V (ไม่ต้องเป็นกราฟเชื่อมต่อ)</td><td>O(V+E)</td></tr></table>
<div class="two"><div><pre>dijkstra(adj, s, t):
  dist[s] = 0; push (0, s)
  while heap not empty:
    (d, u) = pop
    if d > dist[u]: continue
    if u == t: break
    for (v, w) in adj[u]:
      if d + w < dist[v]:
        dist[v] = d + w; parent[v] = u
        push (dist[v], v)
  return path (ตาม parent), dist[t]</pre></div>
<div><pre>kruskal(n, edges):
  sort edges by (w, u, v)
  T = []
  for (u, v, w) in edges:
    if union(u, v):     # คนละชุด
      T.append((u, v, w))
      if len(T) == n-1: break
  return T, sum of w
  # ไม่เชื่อมต่อ -> ได้ forest</pre></div></div>
<p><b>กรณีพิเศษที่รองรับ:</b> กราฟไม่เชื่อมต่อ (Dijkstra แจ้งว่าไปไม่ถึง, Prim ครอบคลุมเฉพาะส่วนของจุดเริ่มต้น, Kruskal ให้ forest พร้อมหมายเหตุ), น้ำหนักเท่ากันหลายเส้น (MST ไม่ unique แต่น้ำหนักรวมเท่ากัน), N=1 M=0, เส้นวนกลับและเส้นซ้ำ (ข้ามพร้อมคำเตือน)</p>

<h2>5. วิธีใช้งานโดยย่อ</h2>
<pre>python src/main.py tests/test1.txt dfs_bfs 0       python src/main.py tests/test1.txt prim 0
python src/main.py tests/test1.txt dijkstra 0 4    python src/main.py tests/test1.txt kruskal
python src/main.py tests/test1.txt                 # เปิดเมนู      python tests/run_tests.py   # ชุดทดสอบ</pre>

<h2>6. ผลการทดสอบ</h2>
<p>มีกรณีทดสอบ %(nc)d กรณี (เกินขั้นต่ำ 7 กรณี) ผ่าน %(np)d กรณี รันด้วย <code>python tests/run_tests.py</code> นอกจากไฟล์ทดสอบ test1-test11 แล้ว ยังตรวจกราฟสุ่ม 300 กราฟเทียบกับวิธีอิสระที่เขียนแยกในชุดทดสอบ
คือ Bellman-Ford (เทียบ Dijkstra) และการลองทุกชุดย่อยของเส้น (brute force เทียบ MST)</p>
<table><tr><th>#</th><th>ข้อมูลนำเข้า</th><th>อัลกอริทึมที่ทดสอบ</th><th>ผลจริง</th><th>ผล</th></tr>%(rows)s</table>

<h3>ตัวอย่างในโจทย์ (test1.txt): ผลรันจริง</h3>
<pre class="th">%(sample)s</pre>
<p>ตรงกับค่าอ้างอิงในโจทย์: Dijkstra 0→4 = 0→1→2→4 น้ำหนัก 6, MST น้ำหนักรวม 8 (Kruskal เลือก (1,2), (0,1), (3,4), (2,4) เหมือนตัวอย่าง), DFS/BFS เยี่ยมครบ 5 จุด ได้ต้นไม้ 4 เส้น
ลำดับของ DFS (0,1,2,4,3) ต่างจาก BFS (0,1,2,3,4) ตามที่โจทย์ระบุว่าลำดับขึ้นกับวิธีและลำดับเพื่อนบ้าน</p>
<div class="two"><div>%(fig1)s</div><div>%(fig2)s</div></div>

<h3>กรณีพิเศษ: ผลรันจริง</h3>
<pre class="th">%(special)s</pre>
<p>ตามลำดับ: Dijkstra ในกราฟไม่เชื่อมต่อ (test4) แจ้งว่าไปไม่ถึงโดยไม่ crash, Kruskal ได้ forest พร้อมหมายเหตุ, ไฟล์ที่มีเส้นวนกลับและเส้นซ้ำ (test5) ข้ามเส้นเหล่านั้นและคำนวณต่อได้, และไฟล์ที่มีจุดยอดนอกช่วง (test8) ถูกปฏิเสธพร้อมเลขบรรทัด</p>

<h2>7. ข้อจำกัด</h2>
<p>(1) รองรับเฉพาะกราฟไม่มีทิศทาง จึงจำลองถนนเดินรถทางเดียวไม่ได้ (2) น้ำหนักต้องไม่ติดลบเพราะ Dijkstra (3) Prim ครอบคลุมเฉพาะส่วนที่เชื่อมกับจุดเริ่มต้น (4) น้ำหนักเป็นค่าคงที่ ไม่สะท้อนการจราจรที่เปลี่ยนตามเวลา
(5) ผลแสดงเป็นข้อความ ไม่มีภาพกราฟจากโปรแกรม (ภาพในรายงานวาดประกอบ) (6) ชุดทดสอบสุ่มใช้กราฟเล็ก (N≤7) เพราะ brute force ต้องลองทุกชุดย่อยของเส้น (7) ลำดับผลของ DFS/BFS ผูกกับการเรียงเพื่อนบ้านตามเลขจุดยอด</p>

<h2>8. การใช้ AI และแหล่งอ้างอิง</h2>
<p><b>การใช้ AI:</b> ใช้ Claude (Anthropic) ช่วยร่างโครงสร้างโค้ด ชุดทดสอบ จัดรูปแบบโค้ดและเอกสาร และร่างรายงาน สมาชิกทั้ง 3 คนตรวจสอบ ทดสอบรันจริง และอธิบายการทำงานของโค้ดได้</p>
<p><b>อ้างอิง:</b></p>
<ul>
<li>Cormen, T. H., Leiserson, C. E., Rivest, R. L., &amp; Stein, C. <i>Introduction to Algorithms</i>. MIT Press. (หัวข้อ BFS/DFS, Minimum Spanning Trees, Single-Source Shortest Paths, Disjoint Sets)</li>
<li>Sedgewick, R., &amp; Wayne, K. (2011). <i>Algorithms</i> (4th ed.). Addison-Wesley Professional. (หัวข้อ 1.5 Union-Find, 4.1 Undirected Graphs, 4.3 Minimum Spanning Trees, 4.4 Shortest Paths) https://algs4.cs.princeton.edu/home/</li>
<li>Python Software Foundation. <i>heapq &mdash; Heap queue algorithm</i>, Python 3.12 Documentation. https://docs.python.org/3.12/library/heapq.html</li>
<li>Python Software Foundation. <i>collections &mdash; Container datatypes (deque)</i>, Python 3.12 Documentation. https://docs.python.org/3.12/library/collections.html#collections.deque</li>
</ul>
<p><b>ภาคผนวก (อยู่ในไฟล์ ZIP):</b> ซอร์สโค้ดทั้งหมดใน <code>src/</code>, ไฟล์ทดสอบใน <code>tests/</code>, บันทึกการแบ่งงาน <code>work_log.md</code></p>
</body></html>""" % dict(nc=len(CASES), np=passed, rows=rows, sample=e(sample), special=e(special), fig1=fig1, fig2=fig2)

out_html = os.path.join(HERE, "_report.html")
with open(out_html, "w", encoding="utf-8") as f:
    f.write(PAGE)
from weasyprint import HTML
HTML(filename=out_html).write_pdf(os.path.join(HERE, "CSS113_Report.pdf"))
os.remove(out_html)
print("สร้างรายงานสำเร็จ")
