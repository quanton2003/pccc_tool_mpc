"""Kiểm thử phần tính toán và rào an toàn, không cần AutoCAD:  python tests/test_don_vi.py"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cad_an_toan as at  # noqa: E402
import cau_hinh_claude as cc  # noqa: E402
import doc_ban_ve as dbv  # noqa: E402
import geom  # noqa: E402
import pccc_tinh as t  # noqa: E402


class BoTri(unittest.TestCase):
    def test_trung_voi_cac_script_mau(self):
        import draw_ring_1000m2 as ring
        import draw_room_15x20_fp as p15
        bt = t.bo_tri((0, 0, 20000, 15000), 3000)
        self.assertEqual((bt.xs, bt.ys, bt.nguon[1]), (p15.XS, p15.YS, p15.MAIN_Y))
        nhanh = sorted((o.dn, o.diem[0][0], o.diem[0][1], o.diem[1][1]) for o in bt.ong if o.vai_tro == "nhanh")
        self.assertEqual(nhanh, sorted(p15.segments()))
        self.assertEqual(t.luoi_dau_phun((0, 0, 40000, 25000), 3000)[:2], (ring.XS, ring.YS))

    def test_gioi_han_va_noi_ong_moi_kich_thuoc(self):
        for w in range(2000, 42000, 2700):
            for h in range(2000, 32000, 3100):
                for huong in ("ngang", "doc"):
                    for nguon in ("dau", "cuoi"):
                        bt = t.bo_tri((500, -700, 500 + w, -700 + h), huong=huong, nguon=nguon)
                        self.assertEqual(bt.canh_bao, [], (w, h))
                        tuyen = [o.diem for o in bt.ong]
                        self.assertEqual(len(geom.connected(bt.nguon, tuyen[:1])), 1)
                        for d in bt.dau:
                            self.assertTrue(any(geom.on_run(d, r) for r in tuyen), (w, h, huong, nguon))

    def test_buoc_qua_lon_co_canh_bao(self):
        self.assertTrue(t.luoi_dau_phun((0, 0, 20000, 15000), 5000)[2])

    def test_du_lieu_sai(self):
        for p, b in (((0, 0, -5, 10), None), ((0, 0, 1e6, 1e6), None), ((0, 0, 9000, 9000), 10)):
            with self.assertRaises(t.LoiDuLieu):
                t.bo_tri(p, b)

    def test_hong_nuoc_phu_du(self):
        for w, h in ((20000, 15000), (40000, 25000), (30000, 18000)):
            for nguon in ("dau", "cuoi"):
                bt = t.bo_tri((0, 0, w, h), 3000, nguon=nguon, keo_dai=3500)
                hong, thieu = t.hong_nuoc(bt, 2, 20000, [(w / 2 - 1400, w / 2 + 1400, "tren")])
                self.assertEqual(thieu, 0, (w, h, nguon, hong))
                self.assertLessEqual(len(hong), 8)      # bản mẫu 1000 m² dùng 8 tủ
                self.assertFalse(any(y == h and abs(x - w / 2) <= 1400 for x, y in hong))


class TieuChuanBoTri(unittest.TestCase):
    """Giới hạn TCVN 7336:2021: Bảng 1, Điều 5.2.3, 5.2.22, Phụ lục B (B.1.9)."""

    def test_khoang_cach_toi_thieu(self):
        self.assertTrue(any("1500" in c for c in t.luoi_dau_phun((0, 0, 6000, 6000), 1000)[2]))
        self.assertEqual(t.luoi_dau_phun((0, 0, 6000, 6000), 1500)[2], [])

    def test_gioi_han_theo_nhom(self):
        self.assertEqual(t.gioi_han("2"), (4000, 2000, []))
        for n in ("4.2", "5", "6", "7"):
            self.assertEqual(t.gioi_han(n)[:2], (3000, 1500))
        self.assertEqual(t.gioi_han("1", "K2-K3")[:2], (4000, 1200))
        self.assertTrue(t.gioi_han("1", "K2-K3", None, 1500)[2])
        for n, kc in (("5", 4000), ("8", None), ("", None)):
            with self.assertRaises(t.LoiDuLieu):
                t.gioi_han(n, max_kc=kc)

    def test_luoi_dat_moi_nhom_moi_tuong(self):
        for nhom in t.NHOM_NGUY_CO:
            for tuong in ("K0-K1", "K2-K3"):
                kc, ct, _ = t.gioi_han(nhom, tuong)
                for w in range(2000, 32000, 1300):
                    for h in range(2000, 22000, 1700):
                        xs, ys, cb = t.luoi_dau_phun((0, 0, w, h), max_kc=kc, max_tuong=ct)
                        self.assertEqual(cb, [], (nhom, tuong, w, h))
                        for d in (xs, ys):
                            self.assertTrue(all(1499 <= b - a <= kc + 1 for a, b in zip(d, d[1:])), (nhom, tuong, w, h, d))

    def test_co_truc(self):
        cb = lambda *a, **k: " ".join(t.bo_tri(*a, **k).canh_bao_ong)
        self.assertIn("nhỏ hơn nhánh", cb((0, 0, 30000, 30000), 3000, dn_truc="DN25"))
        self.assertIn("800", cb((0, 0, 90000, 90000), 3000))
        self.assertIn("m/s", cb((0, 0, 30000, 30000), 3000, nhom="4.1"))
        self.assertIn("Bảng 2", cb((0, 0, 30000, 30000), 3000, nhom="6"))
        self.assertEqual(cb((0, 0, 24000, 15000), 3000, nhom="2"), "")
        self.assertAlmostEqual(t.van_toc("DN100", "2", 500), 3.82, 2)
        self.assertAlmostEqual(t.van_toc("DN100", "2", 60), 1.91, 2)


class LocPhong(unittest.TestCase):
    A, B = [0, 0, 8000, 8000], [9000, 0, 17000, 8000]

    def test_trung_khung_cot(self):
        giu, bo = t.loc_phong([self.A, list(self.A), self.B, [-500, -500, 17500, 8500], [3000, 3000, 3400, 3400]])
        self.assertEqual(sorted(giu), [self.A, self.B])
        self.assertEqual(len(bo), 3)
        self.assertEqual(sorted(b["ly_do"].split()[0] for b in bo), ["cạnh", "khung", "trùng"])

    def test_tuong_hai_net_va_khung_long_nhau(self):
        ngoai = lambda r: [r[0] - 200, r[1] - 200, r[2] + 200, r[3] + 200]
        giu, bo = t.loc_phong([ngoai(self.A), self.A, ngoai(self.B), self.B, [-1000, -1000, 18000, 9000]])
        self.assertEqual(sorted(giu), [self.A, self.B])
        self.assertEqual(len(bo), 3)

    def test_khong_ro_thi_dung(self):
        for ds in ([self.A, [4000, 4000, 12000, 12000]], [[-50000, -50000, 90000, 90000], self.A, self.B]):
            with self.assertRaises(t.LoiDuLieu):
                t.loc_phong(ds)

    def test_phong_ke_nhau_giu_het(self):
        ds = [[i * 4000, j * 3000, i * 4000 + 4000, j * 3000 + 3000] for i in range(40) for j in range(40)]
        giu, bo = t.loc_phong(ds)
        self.assertEqual((len(giu), bo), (1600, []))


class TrucMotHang(unittest.TestCase):
    def test_theo_co_yeu_cau(self):
        p = (0, 0, 20000, 3000)
        self.assertEqual({o.dn for o in t.bo_tri(p, dn_truc="DN80").ong}, {"DN80"})
        self.assertGreater(len({o.dn for o in t.bo_tri(p).ong}), 1)
        self.assertIn("nhỏ hơn cỡ", " ".join(t.bo_tri(p, dn_truc="DN25").canh_bao_ong))
        self.assertEqual(t.bo_tri((0, 0, 20000, 15000)).ong[0].dn, "DN100")


class AnToan(unittest.TestCase):
    def test_ten_file(self):
        self.assertEqual(at.ten_sach(r"..\..\Windows\x.dwg"), "Windows_x")
        self.assertEqual(at.ten_sach("Tầng 1.DWG"), "Tầng 1")
        self.assertEqual(at.ten_sach("con"), "_con")
        self.assertTrue(at.trong_thu_muc_xuat(at.ten_moi("C:/a/b")))

    def test_ten_tang_khong_bi_doi(self):
        import tempfile
        from pathlib import Path
        cu = at.XUAT
        with tempfile.TemporaryDirectory() as tm:
            try:
                at.XUAT = Path(tm).resolve()
                (at.XUAT / "Tang_02.dwg").touch()
                self.assertEqual(at.ten_moi("Tang_02").name, "Tang_02_v2.dwg")
                (at.XUAT / "Tang_02_v2.dwg").touch()
                self.assertEqual(at.ten_moi(at.re.sub(at.DUOI_BAN, "", "Tang_02_v2")).name, "Tang_02_v3.dwg")
                self.assertEqual(at.re.sub(at.DUOI_BAN, "", "Tang_02"), "Tang_02")
            finally:
                at.XUAT = cu

    def test_nguon_bi_tu_choi(self):
        for p in (r"\\may\chia_se\a.dwg", "a.dwg", r"C:\Windows\win.ini", r"C:\khong_co\a.dwg", r"\\?\C:\a.dwg"):
            with self.assertRaises(at.LoiCAD):
                at.kiem_tra_nguon(p)

    def test_chi_ban_lam_viec_duoc_sua(self):
        dau, ngoai = [NS(Name=at.DAU)], [NS(Name="ACAD")]
        doc = lambda f, r, ro=False: NS(FullName=f, RegisteredApplications=r, ReadOnly=ro)
        self.assertTrue(at.la_ban_lam_viec(doc("", dau)))
        self.assertTrue(at.la_ban_lam_viec(doc(str(at.XUAT / "a.dwg"), dau)))
        self.assertFalse(at.la_ban_lam_viec(doc("", ngoai)))
        self.assertFalse(at.la_ban_lam_viec(doc(r"D:\du_an\goc.dwg", dau)))
        self.assertFalse(at.la_ban_lam_viec(doc(str(at.XUAT / "..\\a.dwg"), dau)))
        self.assertFalse(at.la_ban_lam_viec(doc(str(at.XUAT / "a.dwg"), dau, True)))

    def test_khong_co_cong_cu_chay_lenh(self):
        goc = Path(at.__file__).parent
        for f in ("server.py", "ve.py", "doc_ban_ve.py", "cad_an_toan.py"):
            s = (goc / f).read_text(encoding="utf-8")
            for cam in ("SendCommand", "subprocess", "os.system", "eval(", "exec(", ".send(", "PostCommand", "RunMacro"):
                self.assertNotIn(cam, s, f)


class DocBanVe(unittest.TestCase):
    def test_layer_ong(self):
        for ten, co in {"FP-DN25": "DN25", "FP-MAIN-DN100": "DN100", "FP-BRANCH-DN50": "DN50", "FP-MAIN": "chưa rõ DN",
                        "ONG CHUA CHAY D65": "DN65", "FP-LEGEND": None, "A-WALL": None, "FP-TEXT": None,
                        "FP-SPRINKLER-DOWN": None,
                        "PHONG": None, "TUONG": None, "A_ỐNG CHÍNH": "chưa rõ DN"}.items():
            self.assertEqual(dbv.co_layer(ten), co, ten)

    def test_cat_vung(self):
        dai = lambda d, v: round(sum(dbv.math.dist(a, b) for r in dbv.cat_vung(d, v) for a, b in zip(r, r[1:])))
        v = (0, 0, 10, 10)
        for d, n in (([(-5, 5), (5, 5)], 5), ([(-5, 5), (15, 5)], 10), ([(-5, 20), (15, 20)], 0), ([(2, 2), (8, 2), (8, 30)], 14),
                     ([(0, 0), (0, 10)], 10), ([(5, -5), (5, 5), (15, 5), (15, 8), (5, 8)], 15)):
            self.assertEqual(dai(d, v), n, d)
        self.assertEqual(len(dbv.cat_vung([(5, -5), (5, 5), (15, 5), (15, 8), (5, 8)], v)), 2)

    def test_mang_ong_khop_cach_cu(self):
        import random
        rd = random.Random(3)
        for _ in range(40):
            tuyen = []
            for _ in range(rd.randint(1, 30)):
                x, y = rd.randrange(-9, 9) * 1500, rd.randrange(-9, 9) * 1500
                r = [(x, y)]
                for _ in range(rd.randint(1, 3)):
                    dx, dy = rd.choice(((1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (2, -1)))
                    n = rd.randint(1, 5) * 1500
                    r.append((r[-1][0] + dx * n, r[-1][1] + dy * n))
                tuyen.append(r)
            m, g = dbv.MangOng(tuyen), dbv.geom
            nh = m.nhom()
            for i, r in enumerate(tuyen):
                self.assertEqual({j for j, x in enumerate(nh) if x == nh[i]}, g.connected(r[0], tuyen) | {i})
            for r in tuyen:
                for p in (r[0], ((r[0][0] + r[1][0]) / 2, (r[0][1] + r[1][1]) / 2), (r[0][0] + 700, r[0][1])):
                    self.assertEqual(m.tren(p), {i for i, x in enumerate(tuyen) if g.on_run(p, x)})
            self.assertEqual(m.nut(), g.nodes(tuyen))

    def test_chong_chu(self):
        chu = [(f"T{i}", (i * 100, 0, i * 100 + 80, 50)) for i in range(3000)] + [("DE", (299950, 10, 300020, 40))]
        self.assertEqual(dbv.chong_chu(chu, [("ong", (0, 60, 300000, 70))]), [("T2999", "DE")])
        self.assertEqual(dbv.chong_chu([("A", (5, 5, 9, 9))], [("x", (0, 0, 20, 20)), ("y", (1, 1, 20, 20))]), [("A", "x"), ("A", "y")])

    def test_bo_ong_he_khac(self):
        for ten in ("ONG GIO", "ỐNG GIÓ", "ONG DIEN", "ONG THOAT NUOC D110", "CAP NUOC DN50", "THOATNUOC-DN90", "DN100-TEXT", "ONG_HUT_KHOI"):
            self.assertIsNone(dbv.co_layer(ten), ten)
            self.assertIsNotNone(dbv.co_layer(ten, True), ten)     # vẫn được nêu tên trong layer_ong_bo_qua
        for ten, co in {"CAP NUOC CHUA CHAY DN100": "DN100", "ỐNG CẤP NƯỚC CHỮA CHÁY D80": "DN80", "PCCC-ONG DN50": "DN50",
                        "ONG NHANH": "chưa rõ DN", "PIPE": "chưa rõ DN"}.items():
            self.assertEqual(dbv.co_layer(ten), co, ten)


class CauHinhClaude(unittest.TestCase):
    def test_giu_nguyen_phan_con_lai_va_sao_luu(self):
        with tempfile.TemporaryDirectory() as d:
            f, sl = Path(d) / "claude_desktop_config.json", Path(d) / "backup"
            goc = {"preferences": {"a": "tiếng Việt"}, "mcpServers": {"khac": {"command": "x"}}}
            f.write_text(json.dumps(goc), encoding="utf-8")
            cc.cai(f, sl)
            moi = json.loads(f.read_text(encoding="utf-8"))
            self.assertEqual(moi["preferences"], goc["preferences"])
            self.assertEqual(moi["mcpServers"]["khac"], {"command": "x"})
            self.assertIn(cc.TEN, moi["mcpServers"])
            self.assertEqual([json.loads(p.read_text(encoding="utf-8")) for p in sl.iterdir()], [goc])
            cc.go(f, sl)
            self.assertEqual(json.loads(f.read_text(encoding="utf-8")), goc)

    def test_json_hong_thi_khong_dung_vao(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "c.json"
            f.write_text("{hong", encoding="utf-8")
            with self.assertRaises(SystemExit):
                cc.cai(f, Path(d) / "backup")
            self.assertEqual(f.read_text(encoding="utf-8"), "{hong")


if __name__ == "__main__":
    unittest.main()
