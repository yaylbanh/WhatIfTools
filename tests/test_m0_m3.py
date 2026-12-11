"""Kiểm thử M0–M3 không tốn tiền: dùng mock và máy chủ giả lập 9Router / ai33 chạy ngay trong máy.

Chạy: python -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import sys
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

GOC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GOC))

from whatif.config import doc_cau_hinh  # noqa: E402
from whatif.kich_ban import tach_doan  # noqa: E402
from whatif.project import DuAn, VuotNganSach  # noqa: E402

KICH_BAN = GOC / "sources" / "kich-ban-xe-buyt-19.md"


def _wav(so_giay: float = 1.0) -> bytes:
    import io
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000)
        w.writeframes(b"\x00\x00" * int(8000 * so_giay))
    return b.getvalue()


class MayChuGia(BaseHTTPRequestHandler):
    """Giả lập 9Router (/api/health, /v1/chat/completions) và ai33 (/v3/text-to-speech, /v1/task/...)."""
    lan_loi_con_lai = {"doan_3": 1}  # bản toàn truyện đầu tiên sai đoạn 3 -> thử lại toàn văn
    so_lan_goi_chat = 0
    so_lan_gui_tts = {"ai33": 0, "vbee": 0}   # số lần GỬI yêu cầu giọng (mỗi lần gửi là bị tính tiền)
    loi_hoi_con_lai = {"ai33": 0, "vbee": 0}  # số lần hỏi trạng thái sẽ trả lỗi 500 trước khi trả kết quả

    def log_message(self, *a):
        pass

    def _tra(self, ma: int, body: bytes, kieu="application/json"):
        self.send_response(ma); self.send_header("Content-Type", kieu)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/health":
            return self._tra(200, b'{"ok": true}')
        if self.path.startswith("/v1/task/") and MayChuGia.loi_hoi_con_lai["ai33"] > 0:
            MayChuGia.loi_hoi_con_lai["ai33"] -= 1
            return self._tra(500, b'{"error": "tam thoi"}')
        if self.path == "/v1/tts/requests/r1" and MayChuGia.loi_hoi_con_lai["vbee"] > 0:
            MayChuGia.loi_hoi_con_lai["vbee"] -= 1
            return self._tra(500, b'{"error": "tam thoi"}')
        if self.path.startswith("/v1/task/"):
            url = f"http://127.0.0.1:{self.server.server_address[1]}/files/a.wav"
            return self._tra(200, json.dumps({"status": "done", "data": {"audio_url": url}}).encode())
        if self.path == "/v1/tts/requests/r1":
            assert self.headers.get("App-Id") == "app-gia"
            url = f"http://127.0.0.1:{self.server.server_address[1]}/files/a.wav"
            return self._tra(200, json.dumps({"status": "COMPLETED", "audioLink": url}).encode())
        if self.path == "/files/a.wav":
            return self._tra(200, _wav(1.5), "audio/wav")
        self._tra(404, b"{}")

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n)
        if self.path == "/v1/tts":
            body = json.loads(raw)
            assert self.headers.get("Authorization") == "Bearer token-gia" and body["voiceCode"] == "hn_test"
            assert body["mode"] == "async" and body["webhookUrl"]
            MayChuGia.so_lan_gui_tts["vbee"] += 1
            return self._tra(200, b'{"requestId": "r1"}')
        if self.path == "/v3/text-to-speech":
            assert self.headers.get("xi-api-key") == "khoa-gia"
            assert b'name="voice_id"' in raw
            MayChuGia.so_lan_gui_tts["ai33"] += 1
            return self._tra(200, b'{"success": true, "task_id": "t1"}')
        if self.path == "/v1/chat/completions":
            MayChuGia.so_lan_goi_chat += 1
            prompt = json.loads(raw)["messages"][0]["content"]
            if "NHIEM_VU: PHAN_TICH_TOAN_TRUYEN" in prompt:
                data = json.loads(prompt.split("=== DU LIEU KICH BAN JSON ===", 1)[1])
                assert len(data["doan"]) == 14  # mỗi lần gọi đều có toàn truyện
                noi = {"nhan_vat": [{"id": "bac_tu", "ten": "Bác Tư", "mo_ta_hinh": "thin old driver"},
                                    {"id": "ban_11", "ten": "Bạn 11 tuổi", "mo_ta_hinh": "thin boy"}],
                       "dao_cu": [{"id": "xe_19", "ten": "Xe buýt 19", "mo_ta_hinh": "old yellow bus"}], "canh": []}
                for d in data["doan"]:
                    dong = [x for x in d["van_ban"].split("\n") if x.strip()]
                    nguon = iter(x for x in data["nguon_loi"] if x["doan"] == d["so"])
                    key = f"doan_{d['so']}"
                    loi = False
                    if MayChuGia.lan_loi_con_lai.get(key, 0) > 0:
                        MayChuGia.lan_loi_con_lai[key] -= 1
                        loi = True
                    for i, x in enumerate(dong):
                        dau = cuoi = next(nguon)
                        so_tu = len(dau["van_ban"].split())
                        while so_tu < len(x.split()):
                            cuoi = next(nguon)
                            so_tu += len(cuoi["van_ban"].split())
                        noi["canh"].append({"loi_tu": dau["ma"], "loi_den": cuoi["ma"] + (1 if loi and i == 0 else 0),
                                        "nhan_vat": ["bac_tu"], "dao_cu": ["xe_19"],
                                        "hang": "hero" if i == 0 else "nen", "keyframe_prompt": "kf", "motion_prompt": "mp",
                                        "dien_xuat": "Vai sụp, tay đánh yếu, bước chạy ngắn.",
                                        "giong_doc": "Đọc trầm và ngắt theo dấu câu.", "thoi_luong_goi_y": 8,
                                        "chu_tren_man_hinh": None, "sfx": ["Còi 2 tiếng"], "cam_xuc": "la_lam"}
                                       )
            else:
                raise AssertionError("Phân tích phải gửi toàn truyện trong một yêu cầu")
            tra = {"object": "chat.completion",
                   "choices": [{"message": {"content": "```json\n" + json.dumps(noi, ensure_ascii=False) + "\n```"}}]}
            # giống vài nhà cung cấp trong 9Router: dính thêm "data: [DONE]" phía sau
            return self._tra(200, (json.dumps(tra, ensure_ascii=False) + "\n\ndata: [DONE]").encode("utf-8"))
        self._tra(404, b"{}")


class CoSo(unittest.TestCase):
    def setUp(self):
        self.tam = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tam, ignore_errors=True)
        # Không nạp khóa thật; mọi thay đổi môi trường đều được hoàn tác sau test.
        self.enterContext(patch("whatif.config.doc_env"))
        self.enterContext(patch.dict(os.environ, {
            "WHATIF_DU_AN": str(self.tam), "AI33_API_KEY": "khoa-gia",
            "VBEE_APP_ID": "app-gia", "VBEE_TOKEN": "token-gia",
            "NINE_ROUTER_API_KEY": "router-gia", "ELEVENLABS_API_KEY": "eleven-gia",
            "FAL_KEY": "fal-gia", "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost",
        }))
        # Chỉ server giả của test hiện tại được nhận HTTP. Chặn cả chuyển hướng
        # sang máy khác tại tầng socket, trước khi có thể gửi khóa hoặc dữ liệu.
        allowed = {self.may.server_address[:2]} if hasattr(self, "may") else set()
        original_open = urllib.request.urlopen
        original_connect = socket.socket.connect

        def local_open(url, *args, **kwargs):
            raw = url.full_url if isinstance(url, urllib.request.Request) else str(url)
            parsed = urllib.parse.urlsplit(raw)
            if parsed.scheme != "http" or (parsed.hostname, parsed.port or 80) not in allowed:
                raise AssertionError("Test chỉ được gọi HTTP tới máy chủ giả của chính nó")
            return original_open(url, *args, **kwargs)

        def local_connect(sock, address):
            if not isinstance(address, tuple) or address[:2] not in allowed:
                raise AssertionError("Test không được kết nối ra ngoài máy chủ giả")
            return original_connect(sock, address)

        self.enterContext(patch("urllib.request.urlopen", side_effect=local_open))
        self.enterContext(patch.object(socket.socket, "connect", local_connect))
        self.ch = doc_cau_hinh(GOC / "config.toml")
        self.ch["chung"]["chay_song_song"] = 2


class TestM0(CoSo):
    def test_tao_khong_ghi_de_va_tran_ngan_sach(self):
        da = DuAn.tao("thu", KICH_BAN, self.ch)
        with self.assertRaises(Exception):
            DuAn.tao("thu", KICH_BAN, self.ch)
        self.ch["chung"]["ngan_sach_moi_video_usd"] = 1.0
        da.ghi_chi_phi("giong", 0.7)
        da.kiem_ngan_sach(0.2)
        with self.assertRaises(VuotNganSach):
            da.kiem_ngan_sach(0.5)
        self.assertAlmostEqual(da.tong_chi_phi(), 0.7)

    def test_ten_du_an_xau(self):
        with self.assertRaises(Exception):
            DuAn("../ngoai", self.ch, tao_moi=True)


class TestM1(unittest.TestCase):
    def test_tach_14_doan_va_lam_sach(self):
        doan = tach_doan(KICH_BAN.read_text(encoding="utf-8"))
        self.assertEqual(len(doan), 14)
        self.assertEqual(doan[0]["tieu_de"], "Mở lạnh")
        toan = "\n".join(d["van_ban"] for d in doan)
        self.assertNotIn("KIỂM TRA", toan)
        self.assertNotIn("**", toan)
        self.assertNotIn("Trạng thái", toan)

    def test_khong_co_tieu_de_doan(self):
        doan = tach_doan("Câu một.\nCâu hai.\n")
        self.assertEqual(len(doan), 1)


class TestM2M3VoiMayChuGia(CoSo):
    @classmethod
    def setUpClass(cls):
        cls.may = ThreadingHTTPServer(("127.0.0.1", 0), MayChuGia)
        threading.Thread(target=cls.may.serve_forever, daemon=True).start()
        cls.cong = cls.may.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.may.shutdown()
        cls.may.server_close()

    def test_phan_tich_9router_va_giong_ai33(self):
        from whatif.buoc.giong import giong
        from whatif.buoc.phan_tich import phan_tich
        goc = f"http://127.0.0.1:{self.cong}"
        self.ch["phan_tich"]["nha_cung_cap"] = "9router"
        self.ch["phan_tich"]["9router"].update(base_url=goc + "/v1", model="test/model")
        self.ch["chung"]["so_lan_thu_lai"] = 1
        da = DuAn.tao("xe", KICH_BAN, self.ch)
        self.enterContext(patch("time.sleep"))  # bỏ chờ thử lại, tự hoàn tác sau test
        MayChuGia.lan_loi_con_lai = {"doan_3": 1}
        truoc = MayChuGia.so_lan_goi_chat
        kh = phan_tich(da)
        self.assertEqual(MayChuGia.so_lan_goi_chat - truoc, 2)  # một bản sai + một lần sửa toàn truyện
        doan = tach_doan(KICH_BAN.read_text(encoding="utf-8"))
        so_dong = sum(len(d["van_ban"].split("\n")) for d in doan)
        self.assertEqual(len(kh["canh"]), so_dong)
        self.assertEqual([x["id"] for x in kh["nhan_vat"]], ["bac_tu", "ban_11"])
        c = kh["canh"][0]
        self.assertEqual(c["id"], "S001")
        self.assertEqual(c["nhan_vat"], ["bac_tu"])
        self.assertEqual(c["sfx"], ["coi_2_tieng"])
        self.assertEqual(c["cam_xuc"], "binh_thuong")
        self.assertEqual(MayChuGia.lan_loi_con_lai["doan_3"], 0)  # đoạn 3 đã bị trả sai 1 lần và được làm lại

        os.environ["AI33_API_KEY"] = "khoa-gia"
        self.ch["giong"]["nha_cung_cap"] = "ai33"
        self.ch["giong"]["ai33"].update(base_url=goc, voice_id="vbee_test", task_url=goc + "/v1/task/{task_id}")
        da2 = DuAn("xe", self.ch)
        self.assertEqual(giong(da2, chi=["S001", "S002"]), 0)
        c1 = da2.kh["canh"][0]
        self.assertEqual(c1["am_thanh"], "am_thanh/S001.wav")
        self.assertAlmostEqual(c1["thoi_luong"], 1.5, places=2)
        self.assertGreater(da2.tong_chi_phi(), 0)

        # Vbee chính hãng: đổi nhà cung cấp -> chữ ký giọng đổi -> cảnh S001 được tạo lại bằng Vbee
        os.environ["VBEE_APP_ID"], os.environ["VBEE_TOKEN"] = "app-gia", "token-gia"
        self.ch["giong"]["nha_cung_cap"] = "vbee"
        self.ch["giong"]["vbee"] = {"base_url": goc, "voice_id": "hn_test"}
        da3 = DuAn("xe", self.ch)
        self.assertEqual(giong(da3, chi=["S001"]), 0)
        self.assertAlmostEqual(da3.kh["canh"][0]["thoi_luong"], 1.5, places=2)


class TestKhongTraTienHaiLan(CoSo):
    """Lỗi khi hỏi trạng thái / tắt app giữa chừng: thử lại chỉ hỏi tiếp việc cũ, không gửi (trả tiền) lần nữa."""

    @classmethod
    def setUpClass(cls):
        cls.may = ThreadingHTTPServer(("127.0.0.1", 0), MayChuGia)
        threading.Thread(target=cls.may.serve_forever, daemon=True).start()
        cls.goc = f"http://127.0.0.1:{cls.may.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.may.shutdown()
        cls.may.server_close()

    def setUp(self):
        super().setUp()
        self.enterContext(patch("time.sleep"))
        os.environ["AI33_API_KEY"] = "khoa-gia"
        os.environ["VBEE_APP_ID"], os.environ["VBEE_TOKEN"] = "app-gia", "token-gia"
        self.ch["giong"]["ai33"].update(base_url=self.goc, voice_id="vbee_test", task_url=self.goc + "/v1/task/{task_id}")
        self.ch["giong"]["vbee"] = {"base_url": self.goc, "voice_id": "hn_test"}
        self.da = DuAn.tao("tien", KICH_BAN, self.ch)

    def tearDown(self):
        MayChuGia.loi_hoi_con_lai.update(ai33=0, vbee=0)

    def _thu(self, nha: str):
        from whatif.providers import lay_tts
        from whatif.util import LoiHttp, thu_lai
        self.ch["giong"]["nha_cung_cap"] = nha
        dich = self.da.p("am_thanh", "S001")
        truoc = MayChuGia.so_lan_gui_tts[nha]

        # 1) hỏi trạng thái lỗi 500 hai lần, thử lại 2 lần -> chỉ gửi 1 lần
        MayChuGia.loi_hoi_con_lai[nha] = 2
        tts = lay_tts(self.ch, self.da)
        ra = thu_lai(lambda: tts.tao("Xin chào.", dich), 2, self.da.ghi, "S001")
        self.assertTrue(ra.exists())
        self.assertEqual(MayChuGia.so_lan_gui_tts[nha] - truoc, 1)
        self.assertFalse(dich.with_name("S001.cho.json").exists())  # xong thì xóa dấu việc chờ

        # 2) lỗi rồi "tắt app": lần chạy sau (đối tượng mới) hỏi tiếp việc cũ, không gửi lại
        MayChuGia.loi_hoi_con_lai[nha] = 1
        with self.assertRaises(LoiHttp):
            lay_tts(self.ch, self.da).tao("Câu khác.", dich)
        self.assertTrue(dich.with_name("S001.cho.json").exists())
        lay_tts(self.ch, self.da).tao("Câu khác.", dich)
        self.assertEqual(MayChuGia.so_lan_gui_tts[nha] - truoc, 2)

        # 3) lời đọc đổi thì việc chờ cũ không dùng, phải gửi mới
        MayChuGia.loi_hoi_con_lai[nha] = 1
        with self.assertRaises(LoiHttp):
            lay_tts(self.ch, self.da).tao("Câu cũ.", dich)
        lay_tts(self.ch, self.da).tao("Câu mới hẳn.", dich)
        self.assertEqual(MayChuGia.so_lan_gui_tts[nha] - truoc, 4)

    def test_ai33(self):
        self._thu("ai33")

    def test_vbee(self):
        self._thu("vbee")


class TestM2M3Mock(CoSo):
    def test_mock_toan_bo_va_chay_lai_khong_lam_lai(self):
        from whatif.buoc.giong import giong
        from whatif.buoc.phan_tich import kiem_nguyen_van, phan_tich
        ch = doc_cau_hinh(GOC / "config.toml", mock=True)
        da = DuAn.tao("m", KICH_BAN, ch)
        kh = phan_tich(da)
        goc = "\n".join(d["van_ban"] for d in tach_doan(KICH_BAN.read_text(encoding="utf-8")))
        self.assertTrue(kiem_nguyen_van(kh["canh"], goc)[0])
        self.assertEqual(giong(da), 0)
        self.assertTrue(all(c["thoi_luong"] > 0 for c in da.kh["canh"]))
        # đổi lời 1 cảnh -> chỉ cảnh đó làm lại
        da.kh["canh"][4]["loi_doc"] += " Thêm."
        da.luu()
        ky_cu = [c["am_thanh_ky"] for c in da.kh["canh"]]
        giong(da)
        ky_moi = [c["am_thanh_ky"] for c in da.kh["canh"]]
        self.assertEqual(sum(a != b for a, b in zip(ky_cu, ky_moi)), 1)


if __name__ == "__main__":
    unittest.main()
