from app.services.ocr.google_vision import parse_receipt_text
from app.services.ocr.rapidocr import lines_from_rapidocr_result

# Raw text exactly as the RapidOCR adapter produces it for Toco's public
# sample JNE REG marketplace label (two-column Penerima | Pengirim),
# after column-aware line ordering.
TOCO_LABEL_RAW = """toco
INV/11092025/TEC/75300005449
Penerima:
Nama: Jorji
Alamat lengkap: ruko icon
bussiness m1 Cisauk - Jaha 6,
Sampora, Kecamatan Cisauk,
Kabupaten Tangerang, Banten
Nomor Telepon:*********7733
DetailProduk
TESOMNI-tesupdateParacetamol
500mg
JNE
EXPRESS
TOCO250911210859
Asuransi:Ya
:
Berat
1Kg
Quantity
: 1
JenisLayanan:JNEREG
Pengirim:
Nama: tokoipul
Alamatlengkap: Jalan Raya Cisauk,
The Icon Business Park, BSD City,
Sampora, Cisauk, Kabupaten
Tangerang, Banten, Jawa, 15344,
Indonesiajj Jalan Raya Cisauk, The
Icon Business Park, BSD City,
Sampora, Cisauk, Kabupaten
Tangerang,Banten,Jawa,15344,
Indonesiajj
Nomor Telepon: *******1212
Varian
SKU
Qty
OBT-
1
PRC-
500"""


def _box(x1: float, y1: float, x2: float, y2: float) -> list[list[float]]:
    return [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]


def test_lines_two_column_label_reads_left_column_first() -> None:
    # Penerima column at x 40-460, Pengirim column at x 520-960, rows
    # interleaved vertically: a plain top-to-bottom sort would mix them.
    raw_result = [
        (_box(520, 100, 960, 130), "Pengirim:", 0.9),
        (_box(40, 140, 460, 170), "Nama: Jorji", 0.9),
        (_box(520, 140, 960, 170), "Nama: tokoipul", 0.9),
        (_box(40, 100, 460, 130), "Penerima:", 0.9),
        (_box(520, 180, 960, 210), "Alamat lengkap: Jalan Raya Cisauk,", 0.9),
        (_box(40, 180, 460, 210), "Alamat lengkap: ruko icon", 0.9),
    ]
    lines = lines_from_rapidocr_result(raw_result)
    assert lines == [
        "Penerima:",
        "Nama: Jorji",
        "Alamat lengkap: ruko icon",
        "Pengirim:",
        "Nama: tokoipul",
        "Alamat lengkap: Jalan Raya Cisauk,",
    ]


def test_parse_marketplace_label_extracts_recipient_fields() -> None:
    recipient, tracking, address = parse_receipt_text(TOCO_LABEL_RAW)
    assert recipient == "Jorji"
    assert tracking == "TOCO250911210859"
    assert address is not None
    assert "ruko icon" in address
    assert "Kabupaten Tangerang, Banten" in address
    # The sender's street must never leak into the recipient address.
    assert "Jalan Raya Cisauk" not in address


def test_parse_numeric_barcode_connote_fallback() -> None:
    raw = "JNE\n541980009221726\nPenerima: Ibu Listy\nAlamat: Jl. Cimone No 1, Tangerang"
    recipient, tracking, address = parse_receipt_text(raw)
    assert tracking == "541980009221726"
    assert recipient == "Ibu Listy"
    assert address is not None and "Cimone" in address


def test_parse_sender_section_is_never_mined() -> None:
    raw = (
        "Penerima:\nNama: Jorji\nAlamat lengkap: ruko icon, Tangerang\n"
        "Pengirim:\nNama: tokoipul\n081234567890123\nAlamat lengkap: Jalan Raya Cisauk"
    )
    recipient, tracking, address = parse_receipt_text(raw)
    assert recipient == "Jorji"
    # The sender's standalone phone number is not a tracking number.
    assert tracking is None
    assert address is not None and "Cisauk" not in address


def test_parse_classic_single_column_receipt_unchanged() -> None:
    raw = "No. Resi: JNE-12345678\nPenerima: Budi Santoso\nAlamat: Jl. Sudirman No 10\nJakarta Pusat"
    recipient, tracking, address = parse_receipt_text(raw)
    assert tracking == "JNE-12345678"
    assert recipient == "Budi Santoso"
    assert address is not None and "Sudirman" in address and "Jakarta Pusat" in address
