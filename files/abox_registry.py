# -*- coding: utf-8 -*-
"""
abox_registry_clean.py - Nạp 9_di_san_verify_fixed.csv + occurrence_9_di_san_2023_2025_fixed.csv vào ABox.
Chỉ giữ lại các thực thể (địa điểm, đơn vị hành chính, từ vựng, khái niệm, sự kiện, quy tắc thời gian,
mục danh mục, cặp dễ nhầm) liên quan TRỰC TIẾP đến 9 di sản.
"""
import csv
import re
from datetime import datetime
from pathlib import Path

from rdflib import Literal
from rdflib.namespace import RDF, RDFS, XSD

ICH = None
EX = None

DSVH_LIST = "https://dsvh.gov.vn/danh-muc-di-san-van-hoa-phi-vat-the-quoc-gia-1789"
NQ202_NOTE = "Sáp nhập tỉnh theo NQ 202/2025/QH15 (validTo/validFrom theo quy ước đã dùng trong ABox; mốc vận hành [chưa verify])."

# --------------------------------------------------------------------------
# Không gian: chỉ giữ vùng & địa điểm gắn với 9 di sản
# --------------------------------------------------------------------------
PLACES = {
    "Place_DBSCL": ("Place", "Vùng Đồng bằng sông Cửu Long", "Place_NamBo"),
    "Place_NamBo": ("Place", "Vùng Nam Bộ", None),
    "Place_CanThoNewArea": (None, None, "Place_DBSCL"),          # đã tạo trong gen_ich_owl
    "Place_VinhLongNewArea": ("Place", "Vùng tỉnh Vĩnh Long (sau sáp nhập)", "Place_DBSCL"),
    "Place_AnGiangNewArea": ("Place", "Vùng tỉnh An Giang (sau sáp nhập)", "Place_DBSCL"),
    "Place_CanThoOldArea": ("Place", "Vùng TP Cần Thơ (trước sáp nhập)", "Place_CanThoNewArea"),
    "Place_SocTrangArea": (None, None, None),                     # đã có, đã nằm trong CanThoNewArea
    "Place_TraVinhArea": ("Place", "Vùng tỉnh Trà Vinh (cũ)", "Place_VinhLongNewArea"),
    "Place_AnGiangOldArea": ("Place", "Vùng tỉnh An Giang (cũ)", "Place_AnGiangNewArea"),
    # Địa điểm cụ thể của 9 di sản (venue_specific trong CSV)
    "ChuaKhleang": ("CulturalSpace", "Chùa Khleang", "Place_SocTrangArea"),
    "AoBaOm": ("CulturalSpace", "Khu di tích danh lam Ao Bà Om", "Place_TraVinhArea"),
    "SongLongBinh": ("NaturalFeature", "Sông Long Bình", "Place_TraVinhArea"),
    "SongLangThe": ("NaturalFeature", "Sông Láng Thé", "Place_TraVinhArea"),
    "SanDuaBoTaPa": ("Place", "Sân đua bò Tà Pạ – Soài Chek (Tri Tôn)", "Place_AnGiangOldArea"),
    "SanDuaBoVinhTrung": ("Place", "Sân đua bò xã Vĩnh Trung (Tịnh Biên)", "Place_AnGiangOldArea"),
    "SanDuaBoAnCu": ("Place", "Sân đua bò xã An Cư (khu vực chùa Thơ Mít – Tịnh Biên cũ)", "Place_AnGiangOldArea"),
    "MieuBaChuaXuNuiSam": ("CulturalSpace", "Miếu Bà Chúa Xứ núi Sam", "Place_AnGiangOldArea"),
    "LangThoaiNgocHau": ("CulturalSpace", "Lăng Thoại Ngọc Hầu", "Place_AnGiangOldArea"),
}

# AdminUnit cấp tỉnh liên quan trực tiếp đến 9 di sản
ADMINS = {
    "Admin_SocTrang_pre2025": (None, None, "pre", None),          # đã có
    "Admin_TPCanTho_2025": (None, None, "post", None),            # đã có
    "Admin_TPCanTho_pre2025": ("Thành phố Cần Thơ (trước sáp nhập)", "Place_CanThoOldArea", "pre", "Admin_TPCanTho_2025"),
    "Admin_TraVinh_pre2025": ("Tỉnh Trà Vinh", "Place_TraVinhArea", "pre", "Admin_VinhLong_2025"),
    "Admin_AnGiang_pre2025": ("Tỉnh An Giang (trước sáp nhập)", "Place_AnGiangOldArea", "pre", "Admin_AnGiang_2025"),
    "Admin_VinhLong_2025": ("Tỉnh Vĩnh Long (sau sáp nhập)", "Place_VinhLongNewArea", "post", None),
    "Admin_AnGiang_2025": ("Tỉnh An Giang (sau sáp nhập)", "Place_AnGiangNewArea", "post", None),
}

# --------------------------------------------------------------------------
# Từ vựng (type-level) CHỈ liên quan đến 9 di sản
# --------------------------------------------------------------------------
VOCAB = [
    ("DuaBo", "SocialPractice", "Đua bò", "activity"),
    ("RuocTuongBa", "Ritual", "Rước tượng Bà", "activity"),
    ("MuaRoBam", "Performance", "Múa Rô-băm", "activity"),
    ("DienTauNguAm", "Performance", "Diễn tấu nhạc Ngũ âm", "activity"),
    ("DonCaTaiTu_Act", "Performance", "Đờn ca tài tử (trình diễn)", "activity"),
    ("DanNhacNguAm", "MusicalInstrument", "Dàn nhạc Ngũ âm", "object"),
    ("DanKim", "MusicalInstrument", "Đàn kìm", "object"),
    ("DanTranh", "MusicalInstrument", "Đàn tranh", "object"),
    ("SongLan", "MusicalInstrument", "Song lan", "object"),
    ("GuitarPhimLom", "MusicalInstrument", "Guitar phím lõm", "object"),
    ("ChuaKhmer", "PracticeVenue", "Chùa Khmer / sân chùa", "venue"),
    ("TrongGiaDinh", "PracticeVenue", "Trong gia đình", "venue"),
]
USES = [
    ("DienTauNguAm", "DanNhacNguAm"),
    ("DonCaTaiTu_Act", "DanKim"),
    ("DonCaTaiTu_Act", "DanTranh"),
    ("DonCaTaiTu_Act", "SongLan"),
    ("DonCaTaiTu_Act", "GuitarPhimLom"),
]

# Khái niệm (ex-iri) CHỈ liên quan đến 9 di sản
CONCEPTS = [
    ("BaChuaXu", "MythicalBeing", "Bà Chúa Xứ"),
    ("PhatGiaoNamTong", "BeliefSystem", "Phật giáo Nam tông"),
    ("TinNguongBaCau", "BeliefSystem", "Tín ngưỡng Bà – Cậu"),
    ("TinNguongThanTaiThoDia", "BeliefSystem", "Tín ngưỡng Thần tài – Thổ địa"),
    ("BaiBanTo20", "ArtisticElement", "20 bài bản tổ (Đờn ca tài tử)"),
    ("NguoiKinh", "CommunityGroup", "Người Kinh"),
    ("NguoiCham", "CommunityGroup", "Người Chăm"),
    ("NguoiHoa", "CommunityGroup", "Người Hoa"),
    ("NguoiNamBo", "CommunityGroup", "Người Nam Bộ"),
]

# --------------------------------------------------------------------------
# 9 di sản (ID khớp cột id trong 9_di_san_verify_fixed.csv)
# --------------------------------------------------------------------------
U, V, P = "SocialPracticesRitualsFestive", "LeHoiTruyenThong", "PerformingArts"
H = {
    1: dict(
        key="ChoNoiCaiRang", existing=True, cls="PracticeHeritage", reg="listed",
        beliefs=["TinNguongBaCau", "TinNguongThanTaiThoDia"],
    ),
    2: dict(
        key="OocOmBocSocTrang", existing=True, cls="EventHeritage", reg="listed",
        cues=["ChuaKhleang"],
        rules=[
            ("Khmer", "khmer_lunar", (None, 15), (None, 15), "hard", 0, 0, "Kadeuk",
             "Ngày 15 tháng Kadeuk lịch Khmer (CSV). Số thứ tự tháng Khmer chưa chốt nên chỉ ghi monthName."),
            ("VnApprox", "vn_lunar", (10, 14), (10, 15), "approx", 2, 1, None,
             "Quy đổi xấp xỉ sang âm Việt (rằm tháng 10); năm 2025 lệch 1 tháng (đua 4–5/11/2025 = 15–16/9 âm Việt)."),
        ],
    ),
    3: dict(
        key="OkOmBokTraVinh", cls="EventHeritage", label="Lễ hội Ok Om Bok Trà Vinh",
        unesco=U, vn=V, loc="AoBaOm", acts=["LeCungTrang", "DuaGheNgo"],
        cues=["SongLongBinh", "SongLangThe", "ChuaKhmer", "TrongGiaDinh"], bearers=["DongBaoKhmer"], reg="listed",
        alt=dict(noacc="Ok Om Bok Tra Vinh", khmer="Ok Om Bok", local="Lễ cúng trăng"),
        rules=[
            ("Khmer", "khmer_lunar", (None, 14), (None, 15), "hard", 0, 0, "Kadeuk", "14–15 tháng Kadeuk lịch Khmer (CSV)."),
            ("VnApprox", "vn_lunar", (10, 13), (10, 16), "approx", 5, 1, None,
             "≈ 13–16/10 âm Việt; tuần lễ VH–DL rộng hơn cửa sổ; 2014 và 2025 lệch 1 tháng (CSV notes)."),
        ],
    ),
    4: dict(
        key="HoiDuaBoBayNui", cls="EventHeritage", label="Hội đua bò Bảy Núi",
        unesco=U, vn=V, loc="SanDuaBoTaPa", acts=["DuaBo"],
        cues=["SanDuaBoVinhTrung", "SanDuaBoAnCu"], bearers=["DongBaoKhmer", "NguoiKinh"], reg="listed",
        alt=dict(noacc="Hoi dua bo Bay Nui"),
        rules=[
            ("VnApprox", "vn_lunar", (8, 29), (9, 1), "approx", 3, 1, None,
             "Tổ chức nhân dịp Sene Dolta, không trùng đúng ngày; cửa sổ mượn của Sene Dolta, nới ±3 ngày ±1 tháng (CSV: 30/8, 27/8, 29/7 âm)."),
        ],
    ),
    5: dict(
        key="ViaBaChuaXuNuiSam", cls="EventHeritage", label="Lễ hội Vía Bà Chúa Xứ núi Sam",
        unesco=U, vn=V, loc="MieuBaChuaXuNuiSam", acts=["RuocTuongBa"], figures=["BaChuaXu"],
        cues=["LangThoaiNgocHau"], bearers=["NguoiKinh", "DongBaoKhmer", "NguoiCham", "NguoiHoa"],
        reg="listed", unesco_listing="2024-12-04",
        alt=dict(noacc="Le hoi Via Ba Chua Xu nui Sam", listing="Lễ hội Miếu Bà Chúa Xứ núi Sam"),
        rules=[("Main", "vn_lunar", (4, 22), (4, 27), "soft", 8, 0, None, "22–27/4 âm; 2025 cả đợt 14–27/4 âm.")],
    ),
    6: dict(
        key="CholChnamThmay", existing=True, cls="EventHeritage", loc="Place_DBSCL",
        bearers=["DongBaoKhmer"], beliefs=["PhatGiaoNamTong"], cues=["ChuaKhmer", "TrongGiaDinh"], reg="not_listed",
        rules=[("Main", "solar", (4, 13), (4, 16), "soft", 1, 0, None,
                "Giữa tháng 4 dương lịch, 3 ngày (theo lịch Khmer thiên văn); 2023–2025: 13–16/4.")],
    ),
    7: dict(
        key="RoBamSocTrang", cls="PracticeHeritage", label="Nghệ thuật Rô-băm (Sóc Trăng)",
        unesco=P, vn="NgheThuatTrinhDienDanGian", loc="Place_SocTrangArea", realized_by="MuaRoBam",
        bearers=["DongBaoKhmer"], reg="listed",
        alt=dict(noacc="Nghe thuat Ro bam", khmer="Robam"),
    ),
    8: dict(
        key="NhacNguAmSocTrang", cls="PracticeHeritage", label="Nhạc ngũ âm Khmer (Sóc Trăng)",
        unesco=P, vn="NgheThuatTrinhDienDanGian", loc="Place_SocTrangArea", realized_by="DienTauNguAm",
        cues=["DanNhacNguAm", "ChuaKhmer"], bearers=["DongBaoKhmer"], reg="unverified",
        alt=dict(noacc="Nhac ngu am Khmer", khmer="Pinn Peat"),
    ),
    9: dict(
        key="DonCaTaiTu", cls="PracticeHeritage", label="Đờn ca tài tử Nam Bộ",
        unesco=P, vn="NgheThuatTrinhDienDanGian", loc="Place_NamBo", realized_by="DonCaTaiTu_Act",
        cues=["DanKim", "DanTranh", "SongLan", "GuitarPhimLom"], artistic=["BaiBanTo20"],
        bearers=["NguoiNamBo"], reg="listed", unesco_listing="2013-12-05",
        alt=dict(noacc="Don ca tai tu Nam Bo"),
    ),
}

OCC = {
    (2, 2023): ("2023-11-25", "2023-11-27", (10, 13, 10, 15), "SongMaspero_CauQuay_CauCao", None),
    (2, 2024): ("2024-11-14", "2024-11-15", (10, 14, 10, 15), "SongMaspero_CauQuay_CauCao", None),
    (2, 2025): ("2025-11-03", "2025-11-05", (9, 14, 9, 16), "SongMaspero_CauQuay_CauCao",
                "Ngày âm theo lịch Khmer/âm Việt được ghi theo thông tin nguồn trong CSV; không suy rộng ra toàn bộ tuần lễ."),
    (3, 2024): ("2024-11-09", "2024-11-15", (10, 9, 10, 15), "AoBaOm",
                "Khoảng thời gian tuần lễ Văn hóa – Du lịch gắn với Ok Om Bok; không đồng nhất toàn bộ tuần lễ với riêng đêm cúng trăng."),
    (3, 2025): ("2025-10-30", "2025-11-05", (9, 10, 9, 16), "AoBaOm",
                "Khoảng thời gian tuần lễ; đêm hội Ok Om Bok được nguồn ghi ngày 05/11/2025."),
    (4, 2023): ("2023-10-14", "2023-10-14", (8, 30, 8, 30), "SanDuaBoTaPa", None),
    (4, 2024): ("2024-09-29", "2024-09-29", (8, 27, 8, 27), "SanDuaBoVinhTrung", None),
    (4, 2025): ("2025-09-20", "2025-09-20", (7, 29, 7, 29), "SanDuaBoTaPa", None),
    (5, 2023): ("2023-06-09", "2023-06-11", (4, 22, 4, 24), "MieuBaChuaXuNuiSam", None),
    (5, 2024): ("2024-05-22", "2024-06-03", (4, 15, 4, 27), "MieuBaChuaXuNuiSam",
                "Khoảng thời gian đợt lễ hội; lễ khai hội và rước tượng có ngày riêng được nêu trong CSV."),
    (5, 2025): ("2025-05-11", "2025-05-24", (4, 14, 4, 27), "MieuBaChuaXuNuiSam", None),
    (6, 2023): ("2023-04-14", "2023-04-16", None, "Place_DBSCL",
                "Ngày dương lịch theo CSV; không tự quy đổi sang âm lịch Việt."),
    (6, 2024): ("2024-04-13", "2024-04-16", None, "Place_DBSCL",
                "Ngày dương lịch theo CSV; không tự quy đổi sang âm lịch Việt."),
    (6, 2025): ("2025-04-14", "2025-04-16", None, "Place_DBSCL",
                "Ngày dương lịch theo CSV; không tự quy đổi sang âm lịch Việt."),
}

SKIP_OCC = {
    1: "Chợ nổi hoạt động thường nhật; Ngày hội Du lịch gắn với di sản không được xem là occurrence của chính di sản.",
    7: "Nghệ thuật Rô-băm là loại hình thực hành; không lập occurrence định kỳ khi chưa có mốc sự kiện cụ thể.",
    8: "Nhạc ngũ âm Khmer là loại hình thực hành; không lập occurrence định kỳ.",
    9: "Đờn ca tài tử Nam Bộ là loại hình thực hành thường xuyên; không lập occurrence định kỳ.",
}

# Chỉ giữ cặp dễ nhầm giữa các di sản trong 9 di sản
PAIRS = [
    ("Pair_C1", "OocOmBocSocTrang", "OkOmBokTraVinh", ["place"],
     "Cùng gắn với lễ cúng trăng và đua ghe Ngo của người Khmer; phân biệt bằng địa điểm: sông Maspéro/Sóc Trăng và Ao Bà Om, sông Long Bình/Trà Vinh."),
]


def _clean(s):
    return (s or "").strip()


def _unver(*vals):
    return any("[chưa verify]" in _clean(v) or "chưa đối chiếu" in _clean(v) or "nguồn thứ cấp" in _clean(v)
               or "Prompt 1" in _clean(v) for v in vals)


def _dt(d):
    return Literal(d + "T00:00:00", datatype=XSD.dateTime)


def _iso_date(value):
    value = _clean(value)
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(value[:10], fmt).date().isoformat()
        except ValueError:
            pass
    return None


def _id(key):
    return next(i for i, h in H.items() if h["key"] == key)


def build(g, ind, add, kind, alt, csv_dir):
    global ICH, EX
    import gen_ich_owl as gen
    ICH, EX = gen.ICH, gen.EX
    csv_dir = Path(csv_dir)
    her_file = csv_dir / "9_di_san_verify_fixed.csv"
    if not her_file.exists():
        her_file = csv_dir / "9_di_san_verify.csv"
    occ_file = csv_dir / "occurrence_9_di_san_2023_2025_fixed.csv"
    if not occ_file.exists():
        occ_file = csv_dir / "occurrence_9_di_san_2023_2025.csv"

    with open(her_file, encoding="utf-8-sig", newline="") as f:
        rows = {int(r["id"]): r for r in csv.DictReader(f)}
    for row in rows.values():
        row.setdefault("time_rule", row.get("calendar_system", ""))
        row.setdefault("time_rule_source_url", "")
        row.setdefault("other_status", "")
        row.setdefault("notes", "")

    occ_rows = {}
    with open(occ_file, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            current_id = int(row["heritage_id"])
            key = (current_id, int(row["year"]))
            if key in occ_rows:
                raise ValueError(f"Occurrence bị trùng: {key}")
            occ_rows[key] = row

    assert set(rows) == set(H), f"ID trong CSV không khớp bảng H: CSV={sorted(rows)}, H={sorted(H)}"
    lit = lambda v, lang="vi": Literal(v, lang=lang)

    # ---- không gian / hành chính ----
    for key, (cls, label, within) in PLACES.items():
        node = EX[key]
        if cls:
            ind(node, ICH[cls], label)
        if within:
            add(node, ICH.locatedWithin, EX[within])
    for key, (label, covers, era, succ) in ADMINS.items():
        node = EX[key]
        if label:
            ind(node, ICH.AdminUnit, label, comment=NQ202_NOTE)
            g.add((node, ICH.adminLevel, Literal("province")))
            g.add((node, ICH.validTo if era == "pre" else ICH.validFrom,
                   _dt("2025-06-11" if era == "pre" else "2025-06-12")))
            add(node, ICH.coversPlace, EX[covers])
        if succ:
            add(node, ICH.succeededBy, EX[succ])

    # ---- từ vựng ----
    for iri, cls, label, ck in VOCAB:
        ind(ICH[iri], ICH[cls], label, comment="Liên quan trực tiếp đến 9 di sản (từ CSV / Khung thực thể).")
        if ck:
            kind(ICH[iri], ck)
    for a, o in USES:
        add(ICH[a], ICH.usedObjectOfType, ICH[o])
    for iri, cls, label in CONCEPTS:
        ind(EX[iri], ICH[cls], label)
    ind(ICH.NgheThuatTrinhDienDanGian, ICH.VnCategory, "Nghệ thuật trình diễn dân gian")

    # ---- 9 di sản ----
    labels = {hid: (H[hid].get("label") or str(g.value(EX[H[hid]["key"]], RDFS.label))) for hid in H}
    for hid in sorted(H):
        h, r = H[hid], rows[hid]
        node = EX[h["key"]]
        status = "verified" if r["verify_level"].startswith("Cao") and not _unver(r["qd_number"], r["qd_date"]) else "unverified"
        if not h.get("existing"):
            ind(node, ICH[h["cls"]], h["label"], status=status)
        g.add((node, ICH.datasetId, Literal(hid)))
        g.add((node, ICH.registryStatus, Literal(h["reg"])))
        if h.get("alt"):
            alt(node, **h["alt"])
        if not h.get("existing") and h["reg"] != "not_listed":
            g.add((node, ICH.listingName, lit(_clean(r["registry_name"]).split(" (")[0])))
        for c, txt in [("Địa bàn gốc trong Danh mục", r["registry_location_original"]),
                       ("Địa bàn sau 2025 (CSV)", r["admin_after_2025"]), ("Quy tắc thời gian (CSV)", r["time_rule"]),
                       ("Ghi chú (CSV)", r["notes"]), ("Trạng thái khác (CSV)", r["other_status"]),
                       ("Mức verify (CSV)", r["verify_level"])]:
            if _clean(txt):
                g.add((node, RDFS.comment, lit(f"{c}: {_clean(txt)}")))
        for col in ("registry_name_source_url", "time_rule_source_url", "venue_source_url", "community_source_url"):
            for u in re.findall(r"https?://\S+", r.get(col, "")):
                g.add((node, ICH.source, Literal(u.rstrip(";,"), datatype=XSD.anyURI)))
        if h.get("unesco") and not h.get("existing"):
            add(node, ICH.unescoDomain, ICH[h["unesco"]])
        if h.get("vn") and not h.get("existing"):
            add(node, ICH.vnCategory, ICH[h["vn"]])
        if h.get("loc"):
            add(node, ICH.hasLocality, EX[h["loc"]])
        for a in h.get("acts", []):
            add(node, ICH.typicallyIncludes, ICH[a])
        for c in h.get("cues", []):
            cn = ICH[c] if (ICH[c], RDF.type, None) in g else EX[c]
            add(node, ICH.hasCue, cn)
            if cn == EX[c] and (cn, ICH.cueKind, None) not in g:
                kind(cn, "place")
        for f in h.get("figures", []):
            add(node, ICH.veneratesFigure, EX[f])
        for b in h.get("beliefs", []):
            add(node, ICH.hasBelief, EX[b])
        for b in h.get("bearers", []):
            add(node, ICH.bearerGroup, EX[b])
        for a in h.get("artistic", []):
            add(node, ICH.hasArtisticElement, EX[a])
        if h.get("realized_by"):
            add(ICH[h["realized_by"]], ICH.realizesPractice, node)

        # TemporalRule
        for suf, cal, (ms, ds), (me, de), strength, tol_d, tol_m, mname, note in h.get("rules", []):
            rn = EX[f"{h['key']}_Rule_{suf}"]
            rstatus = "unverified" if (strength == "approx" or _unver(r["time_rule"], note)) else status
            ind(rn, ICH.TemporalRule, f"Quy tắc thời gian – {labels[hid]} ({suf})", status=rstatus, comment=note)
            g.add((rn, ICH.calendarSystem, Literal(cal)))
            for p, v in [(ICH.monthStart, ms), (ICH.dayStart, ds), (ICH.monthEnd, me), (ICH.dayEnd, de)]:
                if v is not None:
                    g.add((rn, p, Literal(v)))
            g.add((rn, ICH.ruleStrength, Literal(strength)))
            g.add((rn, ICH.toleranceDays, Literal(tol_d, datatype=XSD.nonNegativeInteger)))
            g.add((rn, ICH.toleranceMonths, Literal(tol_m)))
            g.add((rn, ICH.recurrence, Literal("annual")))
            if mname:
                g.add((rn, ICH.monthName, Literal(mname)))
            add(node, ICH.hasTemporalRule, rn)

        # ListingEntry
        if h["reg"] != "not_listed":
            le = EX[f"Listing_{h['key']}_QG"]
            qd_iso = _iso_date(r["qd_date"])
            qd_unver = _unver(r["qd_number"], r["qd_date"]) or qd_iso is None
            ind(le, ICH.ListingEntry, f"{labels[hid]} (Danh mục QG)", status="unverified" if qd_unver else "verified",
                comment=f"CSV: QĐ {_clean(r['qd_number'])}, ngày {_clean(r['qd_date'])}")
            g.add((le, ICH.listType, Literal("QG")))
            m = re.match(r"^(\d+/QĐ-BVHTTDL)", _clean(r["qd_number"]))
            if m:
                g.add((le, ICH.decisionNumber, Literal(m.group(1))))
            if qd_iso:
                g.add((le, ICH.decisionDate, _dt(qd_iso)))
            for u in re.findall(r"https?://\S+", r["qd_source_url"]) or [DSVH_LIST]:
                g.add((le, ICH.sourceURL, Literal(u.rstrip(";,"), datatype=XSD.anyURI)))
            add(node, ICH.hasListing, le)
        if h.get("unesco_listing"):
            lu = EX[f"Listing_{h['key']}_UNESCO"]
            ind(lu, ICH.ListingEntry, f"{labels[hid]} (UNESCO – Danh sách đại diện)",
                comment=f"CSV other_status: {_clean(r['other_status'])}")
            g.add((lu, ICH.listType, Literal("UNESCO")))
            g.add((lu, ICH.decisionDate, _dt(h["unesco_listing"])))
            for u in re.findall(r"https?://\S+", r["other_status"] + " " + r["notes"]):
                if not any(k in u for k in ("bvhttdl", "vietnamplus", "unesco")):
                    continue
                g.add((lu, ICH.sourceURL, Literal(u.rstrip(";,"), datatype=XSD.anyURI)))
            add(node, ICH.hasListing, lu)

    # ---- Occurrence ----
    for (hid, year), row in sorted(occ_rows.items()):
        if hid in SKIP_OCC:
            g.add((EX[H[hid]["key"]], RDFS.comment, lit(f"Mốc {year} trong CSV occurrence bị bỏ qua: {SKIP_OCC[hid]}")))
            continue
        start, end, lunar, venue, derived = OCC[(hid, year)]
        on = EX[f"{H[hid]['key']}_{year}"]
        ind(on, ICH.Occurrence, f"{labels[hid]} {year}", status="unverified",
            source=_clean(row["source_url"]), comment="CSV: " + _clean(row["actual_dates_and_lunar_equivalent"]))
        if derived:
            g.add((on, RDFS.comment, lit("Suy diễn: " + derived)))
        add(on, ICH.occurrenceOf, EX[H[hid]["key"]])
        g.add((on, ICH.startDate, _dt(start)))
        if end:
            g.add((on, ICH.endDate, _dt(end)))
        if lunar:
            for p, v in zip([ICH.lunarStartMonth, ICH.lunarStartDay, ICH.lunarEndMonth, ICH.lunarEndDay], lunar):
                if v is not None:
                    g.add((on, p, Literal(v)))
        add(on, ICH.tookPlaceAt, EX[venue])
        if (hid, year) == (2, 2025):
            add(on, ICH.tookPlaceAt, EX.ChuaKhleang)

    # ---- cặp dễ nhầm trong 9 di sản ----
    for pid, a, b, kinds, note in PAIRS:
        p = ind(EX[pid], ICH.ConfusablePair, f"Cặp dễ nhầm: {labels[_id(a)]} / {labels[_id(b)]}")
        add(p, ICH.hasMember, EX[a], EX[b])
        add(EX[a], ICH.confusableWith, EX[b])
        for k in kinds:
            g.add((p, ICH.discriminatorKind, Literal(k)))
        g.add((p, ICH.discriminatorNote, lit(note)))

    if (EX.Pair_A1, RDFS.label, None) in g:
        pass
    elif (EX.Pair_A1, RDF.type, None) in g:
        g.add((EX.Pair_A1, RDFS.label, lit("Cặp dễ nhầm: Oóc Om Bóc Sóc Trăng / Tết Chôl Chnăm Thmây")))
