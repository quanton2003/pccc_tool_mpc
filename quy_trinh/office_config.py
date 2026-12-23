"""Dữ liệu đầu vào của bản vẽ văn phòng 30000 x 18000 (đơn vị mm).

Mọi con số bố trí là GIẢ ĐỊNH THỬ NGHIỆM, chưa đối chiếu quy chuẩn.
"""
L, B = 30000, 18000
SCALE = 50                      # tỷ lệ in chính 1:50
STYLE, DIMSTYLE = "VN_ARIAL", "DIM_50"

# ---------------------------------------------------------------- LAYER
# tên: (màu ACI, nét 1/100 mm, kiểu nét, có in)
LAYERS = {
    "A-WALL": (8, 25, "Continuous", True),
    "A-DOOR": (32, 25, "Continuous", True),
    "A-WINDOW": (140, 18, "Continuous", True),
    "A-FURN": (9, 13, "Continuous", True),
    "A-TEXT": (7, 25, "Continuous", True),
    "A-DIM": (94, 18, "Continuous", True),
    "A-ROOM": (252, 9, "Continuous", False),
    "FP-MAIN": (1, 70, "Continuous", True),
    "FP-FEED": (30, 50, "Continuous", True),
    "FP-BRANCH": (6, 35, "Continuous", True),
    "FP-DRAIN": (36, 35, "Continuous", True),
    "FP-HEAD": (150, 25, "Continuous", True),
    "FP-FITT": (12, 25, "Continuous", True),
    "FP-VALVE": (1, 35, "Continuous", True),
    "FP-EQUIP": (1, 35, "Continuous", True),
    "FP-TAG": (7, 18, "Continuous", True),
    "FP-CHECK": (20, 35, "Continuous", True),
    "FA-DET": (200, 30, "Continuous", True),
    "FA-DEV": (1, 30, "Continuous", True),
    "FA-PANEL": (1, 50, "Continuous", True),
    "FA-WIRE-DET": (200, 25, "DASHED2", True),
    "FA-WIRE-NAC": (30, 25, "DASHDOT2", True),
    "FA-TAG": (7, 18, "Continuous", True),
    "FA-CHECK": (20, 35, "Continuous", True),
    "EV-SIGN": (94, 35, "Continuous", True),
    "EV-LIGHT": (32, 30, "Continuous", True),
    "EV-ROUTE": (94, 50, "DASHED2", True),
    "EV-TAG": (7, 18, "Continuous", True),
    "EV-CHECK": (20, 35, "Continuous", True),
    "Z-FRAME": (7, 50, "Continuous", True),
    "Z-TABLE": (7, 18, "Continuous", True),
    "Z-VPORT": (8, 9, "Continuous", False),
}
PIPES = {"FP-MAIN": ("ONG-CHINH", "Đường ống chính", 60),
         "FP-FEED": ("ONG-PP", "Đường ống phân phối vào phòng", 45),
         "FP-BRANCH": ("ONG-NHANH", "Đường ống nhánh", 30),
         "FP-DRAIN": ("ONG-XA", "Đường ống xả/thử", 30)}
WIRES = {"FA-WIRE-DET": ("DAY-TH", "Dây tín hiệu đầu báo, nút nhấn"),
         "FA-WIRE-NAC": ("DAY-CD", "Dây tín hiệu chuông, đèn báo cháy")}

# ---------------------------------------------------------------- BLOCK THIẾT BỊ
# tên block: (layer, tiền tố mã, số chữ số, tên thiết bị, nửa kích thước x/y, ĐVT)
DEV = {
    "PC_SPRINKLER": ("FP-HEAD", "SP", 3, "Đầu phun sprinkler", (120, 120), "cái"),
    "PC_TEE": ("FP-FITT", "TE", 2, "Tê", (50, 50), "cái"),
    "PC_ELBOW": ("FP-FITT", "CO", 2, "Co 90°", (45, 45), "cái"),
    "PC_SLEEVE": ("FP-FITT", "OL", 2, "Ống lồng xuyên tường", (90, 70), "cái"),
    "PC_GATE": ("FP-VALVE", "VC", 2, "Van chặn", (90, 150), "cái"),
    "PC_ALARMV": ("FP-VALVE", "VB", 2, "Van báo động", (180, 180), "bộ"),
    "PC_DRAIN": ("FP-VALVE", "VX", 2, "Van xả/thử", (150, 90), "cái"),
    "PC_FLOWSW": ("FP-VALVE", "CT", 2, "Công tắc dòng chảy", (130, 130), "cái"),
    "PC_CONN": ("FP-VALVE", "KN", 2, "Điểm kết nối nguồn nước", (150, 150), "điểm"),
    "PC_HOSECAB": ("FP-EQUIP", "TC", 2, "Tủ chữa cháy", (300, 100), "tủ"),
    "PC_EXT": ("FP-EQUIP", "BC", 2, "Bình chữa cháy", (100, 100), "bình"),
    "BC_SMOKE": ("FA-DET", "BK", 2, "Đầu báo khói", (150, 150), "cái"),
    "BC_HEAT": ("FA-DET", "BN", 2, "Đầu báo nhiệt", (150, 150), "cái"),
    "BC_MCP": ("FA-DEV", "NN", 2, "Nút nhấn khẩn cấp", (120, 120), "cái"),
    "BC_BELL": ("FA-DEV", "CB", 2, "Chuông báo cháy", (120, 120), "cái"),
    "BC_LAMP": ("FA-DEV", "DB", 2, "Đèn báo cháy", (120, 120), "cái"),
    "BC_PANEL": ("FA-PANEL", "TT", 2, "Tủ trung tâm báo cháy", (400, 200), "tủ"),
    "TN_EXIT": ("EV-SIGN", "EX", 2, "Đèn EXIT", (250, 100), "cái"),
    "TN_EMLIGHT": ("EV-LIGHT", "SC", 2, "Đèn chiếu sáng sự cố", (160, 80), "cái"),
}
CHECK_BLOCK = "KS_CHECK"        # điểm chờ kỹ sư, không phải vật tư
ARROW_BLOCK = "TN_ARROW"        # mũi tên hướng thoát, không phải vật tư

# ---------------------------------------------------------------- KIẾN TRÚC
# id: (tên, x0, y0, x1, y1 mép thông thủy, vị trí chữ)
ROOMS = {
    "VP1": (("PHÒNG LÀM VIỆC 1",), 200, 10100, 10000, 17800, (7500, 11400)),
    "VP2": (("PHÒNG LÀM VIỆC 2",), 10100, 10100, 19900, 17800, (17400, 11400)),
    "HOP": (("PHÒNG HỌP",), 20000, 10100, 29800, 17800, (28000, 11400)),
    "KLV": (("KHU LÀM VIỆC CHUNG",), 200, 200, 19900, 7900, (8800, 7000)),
    "KHO": (("KHO HỒ SƠ",), 20000, 200, 24900, 7900, (23375, 7400)),
    "KTH": (("PHÒNG", "KỸ THUẬT"), 25000, 200, 29800, 7900, (28400, 7350)),
    "HL": (("HÀNH LANG",), 200, 8000, 29800, 10000, (7000, 8800)),
}
ROOM_NAME = {k: " ".join(v[0]).capitalize() for k, v in ROOMS.items()}
# (trục, tọa độ tim, từ, đến, dày, [(mở từ, mở đến)])
_WN = [(x - 1200, x + 1200) for x in (2650, 7550, 12550, 17450, 22450, 27350)]
_WS = [(x - 1200, x + 1200) for x in (2660, 7590, 12510, 17440)]
WALLS = [
    ("x", 100, 0, L, 200, _WS), ("x", B - 100, 0, L, 200, _WN),
    ("y", 100, 200, B - 200, 200, [(8400, 9600)]),
    ("y", L - 100, 200, B - 200, 200, [(8400, 9600)]),
    ("x", 7950, 200, L - 200, 100, [(4000, 5600), (12400, 14000), (21000, 21900), (26000, 26900)]),
    ("x", 10050, 200, L - 200, 100, [(4000, 4900), (14000, 14900), (24500, 26100)]),
    ("y", 10050, 10100, 17800, 100, []), ("y", 19950, 10100, 17800, 100, []),
    ("y", 19950, 200, 7900, 100, []), ("y", 24950, 200, 7900, 100, []),
]
WINDOWS = [(a, 0) for a, _ in _WS] + [(a, B - 200) for a, _ in _WN]
# cánh cửa: (bản lề x, y, rộng cánh, góc quay, lật y)
DOORS = [
    (4000, 10100, 900, 0, 1), (14000, 10100, 900, 0, 1),
    (24500, 10100, 800, 0, 1), (26100, 10100, 800, 180, -1),
    (4000, 7900, 800, 0, -1), (5600, 7900, 800, 180, 1),
    (12400, 7900, 800, 0, -1), (14000, 7900, 800, 180, 1),
    (21000, 7900, 900, 0, -1), (26000, 7900, 900, 0, -1),
    (0, 8400, 600, 90, 1), (0, 9600, 600, -90, -1),          # lối thoát A, mở ra ngoài
    (L, 8400, 600, 90, -1), (L, 9600, 600, -90, 1),          # lối thoát B, mở ra ngoài
]
FURN = (
    [("NT_DESK", x + dx, y, 0) for dx in (0, 9900) for y in (16800, 14300)
     for x in (1900, 4100, 6300, 8500)]
    + [("NT_DESK", x, y, r) for x in (1700, 3300, 4900, 6500, 9900, 11500, 13100, 14700)
       for y, r in ((900, 180), (3300, 0), (4010, 180))]
    + [("NT_ROUND", 17700, 1700, 0), ("NT_ROUND", 17700, 4500, 0), ("NT_MEETING", 24900, 14800, 0)]
    + [("NT_SHELF", x, y, 90) for x in (20250, 22250, 22710, 24650) for y in (1000, 2210, 3420, 4630)]
    + [("NT_EQUIP", 29450, y, 90) for y in (3000, 3900, 4800)]
)

# ---------------------------------------------------------------- GIẢ ĐỊNH BỐ TRÍ
SP_MAX_AREA, SP_MAX_SPACING, SP_MAX_WALL = 12.0, 4000, 2000
SP_CORRIDOR_SPACING = 3500
SMOKE_MAX_AREA, HEAT_MAX_AREA = 50.0, 25.0
MAIN_Y, CORR_Y, SUPPLY_X = 9500, 9000, 25500
FEED_X = {"VP1": 800, "VP2": 10700, "HOP": 20600, "KLV": 19400, "KHO": 24400, "KTH": 29300}
TRUNK_DET, TRUNK_NAC, DEV_Y = 8500, 8320, 8150

FA_GROUPS = [(600, 1200, 1800), (14600, 15200, 15800), (27850, 28400, 28950)]  # nút, chuông, đèn
HOSECABS = [(7500, 9900), (23000, 9900)]
EXTS = [(8050, 9900), (23550, 9900), (6000, 7750), (14400, 7750), (22200, 7750), (27150, 7750)]
EXITS = [(480, 9750), (16000, 9750), (29520, 9750), (3650, 7650), (12050, 7650), (26450, 10350)]
EMLIGHTS = [(3500, 9300), (10000, 9300), (16500, 9300), (23000, 9300), (27000, 9300),
            (5100, 13000), (15000, 13000), (24900, 12600), (3000, 6800), (11200, 6800),
            (20700, 7000), (26000, 6600)]
ROUTES = {
    "VP1": [(9700, 17500), (9700, 12600), (4450, 10900), (4450, 9000), (0, 9000)],
    "VP2": [(19600, 17500), (19600, 12600), (14450, 10900), (14450, 8850), (0, 8850)],
    "KLV": [(19600, 500), (19600, 5600), (13200, 7300), (13200, 8700), (0, 8700)],
    "HOP": [(20400, 17500), (20400, 12500), (25300, 10900), (25300, 9000), (L, 9000)],
    "KHO": [(23675, 500), (23675, 6300), (21450, 7300), (21450, 8850), (L, 8850)],
    "KTH": [(29500, 500), (28700, 1500), (28700, 5500), (26450, 7300), (26450, 8700), (L, 8700)],
}
ARROWS = [(2200, 8850, 180), (6200, 9000, 180), (11000, 8850, 180),
          (23500, 8850, 0), (28000, 8850, 0)]

ASSUMPTIONS = [
    f"Sprinkler: tối đa {SP_MAX_AREA:g} m²/đầu, khoảng cách ≤ {SP_MAX_SPACING} mm, cách tường ≤ {SP_MAX_WALL} mm.",
    f"Sprinkler hành lang: một hàng, khoảng cách ≤ {SP_CORRIDOR_SPACING} mm.",
    f"Đầu báo khói ≤ {SMOKE_MAX_AREA:g} m²/đầu; đầu báo nhiệt (phòng kỹ thuật) ≤ {HEAT_MAX_AREA:g} m²/đầu.",
    "30000 x 18000 mm là kích thước phủ bì; tường ngoài dày 200, vách trong dày 100.",
    "Công trình một tầng, hai cửa thoát ra thẳng bên ngoài; trần phẳng, không có dầm cản.",
    "Chiều dài ống, dây đo trên mặt bằng; chưa gồm đoạn đứng, dự phòng, hao hụt.",
    "Nhánh ra từng đầu phun chưa tính phụ kiện (tê/cút giảm) riêng.",
    "Không ghi đường kính ống, lưu lượng, áp lực vì chưa có tính toán thủy lực.",
]
# mã: (layer, x, y, nội dung)
CHECKS = [
    ("FP-CHECK", 26150, 700, "Nguồn nước, lưu lượng, áp lực, đường kính ống và vị trí trụ đứng: cần tính toán thủy lực."),
    ("FP-CHECK", 27300, 4700, "Phòng kỹ thuật có thiết bị điện: có dùng sprinkler nước hay giải pháp khác?"),
    ("FP-CHECK", 21700, 3000, "Kho hồ sơ: phân nhóm nguy cơ cháy, chiều cao kệ, mật độ phun."),
    ("FP-CHECK", 20100, 8400, "Các điểm ống xuyên tường: yêu cầu chèn bịt ngăn cháy và giới hạn chịu lửa của vách."),
    ("FP-CHECK", 9000, 9800, "Tủ và bình chữa cháy: số lượng, loại, bán kính bảo vệ."),
    ("FP-CHECK", 14000, 5000, "Khoảng cách, diện tích bảo vệ và loại đầu phun: đối chiếu tiêu chuẩn hiện hành."),
    ("FA-CHECK", 28450, 500, "Vị trí tủ trung tâm: có người trực 24/24, nguồn dự phòng, ngăn cháy."),
    ("FA-CHECK", 5100, 4600, "Loại, số lượng, khoảng cách đầu báo; cách đi dây (vòng kín hay tia), chống cháy cho cáp."),
    ("FA-CHECK", 16800, 8250, "Vị trí nút nhấn, mức âm và mức sáng của chuông đèn báo cháy."),
    ("EV-CHECK", 1200, 9500, "Lối thoát A: chiều rộng, số người thoát, không gian an toàn bên ngoài."),
    ("EV-CHECK", 28500, 9500, "Lối thoát B: chiều rộng, số người thoát, chiều dài đường thoát cho phép."),
    ("EV-CHECK", 14700, 7500, "Cửa phòng đông người: số cửa, chiều mở cửa (đang mở vào trong)."),
    ("EV-CHECK", 18000, 9700, "Độ rọi, thời gian duy trì và số lượng đèn sự cố, đèn EXIT."),
]
