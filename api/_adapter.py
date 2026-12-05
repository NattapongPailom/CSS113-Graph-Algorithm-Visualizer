"""ตัวเชื่อมกับ Vercel (Python Serverless Function)

ใช้ Handler ของ src/web.py ทั้งหมด (ตรวจคำขอ, รัน trace, ข้อความ error, CSP เหมือนเดิม)
ต่างจากการรันในเครื่องเพียงสามจุด:
  1. ตรวจ Origin ให้ตรงกับ Host ของคำขอ (บน Vercel โดเมนไม่ใช่ 127.0.0.1)
  2. _drain ไม่ทำอะไร (ไม่มี socket จริงให้ระบายข้อมูลค้าง)
  3. เส้นทางถูกกำหนดจากไฟล์ฟังก์ชัน ไม่ขึ้นกับการ rewrite ของ Vercel
ไฟล์ที่ขึ้นต้นด้วย _ ไม่ถูกนับเป็นฟังก์ชัน
"""
import os
import sys
from urllib.parse import urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import web  # noqa: E402


class AdapterHandler(web.Handler):
    route = "/"

    def _check_origin(self):
        host = (self.headers.get("Host") or "").strip().lower()
        if not host:
            self._error(403, "bad_host", "Host ไม่ถูกต้อง")
            return False
        origin = self.headers.get("Origin")
        if origin is not None:
            parts = urlsplit(origin.strip().lower())
            if parts.scheme not in ("http", "https") or parts.netloc != host:
                self._error(403, "bad_origin", "Origin ไม่ถูกต้อง")
                return False
        return True

    def _drain(self):
        pass

    def _dispatch(self):
        self.path = self.route
        web.Handler._dispatch(self)

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_HEAD = _dispatch
