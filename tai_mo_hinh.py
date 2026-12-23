# -*- coding: utf-8 -*-
"""Tải một lần dữ liệu OCR tiếng Việt và mô hình embedding vào mo_hinh/ (khoảng 150 MB), kiểm tra SHA-256.

    python tai_mo_hinh.py            # tải phần còn thiếu
    python tai_mo_hinh.py --kiem     # chỉ kiểm tra, không kết nối mạng
Máy không có Internet: chép thư mục mo_hinh từ máy đã cài. Không gửi dữ liệu nào đi.
"""
import hashlib
import os
import sys
import urllib.request
from pathlib import Path

GOC = Path(__file__).resolve().parent / "mo_hinh"
TEP = [
    ("tessdata/vie.traineddata", "https://github.com/tesseract-ocr/tessdata_best/raw/main/vie.traineddata",
     "b6b49293d95d0b6dbd8780174627e82c75be957b6f4ed9862155540d6b00bb45"),
    ("e5/model.onnx", "https://huggingface.co/Xenova/multilingual-e5-small/resolve/main/onnx/model_quantized.onnx",
     "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193"),
    ("e5/tokenizer.json", "https://huggingface.co/intfloat/multilingual-e5-small/resolve/main/tokenizer.json",
     "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"),
]


def bam(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    thieu = 0
    for ten, url, sha in TEP:
        p = GOC / ten
        if p.exists() and bam(p) == sha:
            print("OK  ", ten)
            continue
        if "--kiem" in sys.argv:
            print("THIẾU/SAI", ten)
            thieu += 1
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        tam = p.with_name(p.name + ".tam")
        print("Tải ", ten, flush=True)
        with urllib.request.urlopen(url, timeout=60) as r, open(tam, "wb") as f:
            while k := r.read(1 << 20):
                f.write(k)
        if bam(tam) != sha:
            tam.unlink()
            print("SAI MÃ KIỂM TRA, đã bỏ file tải:", ten)
            thieu += 1
            continue
        os.replace(tam, p)
    return 1 if thieu else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
