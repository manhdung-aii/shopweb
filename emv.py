def _f(i, v):
    v = str(v)
    return f"{i}{len(v):02d}{v}"
def _crc(p):
    crc = 0xFFFF
    for b in p.encode():
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return f"{crc:04X}"
def build_qr_payload(bank_code, acc, amount, code):
    inner = _f("00", str(bank_code)) + _f("01", str(acc))
    guid = _f("00", "A000000727") + _f("01", inner) + _f("02", "QRIBFTTA")
    p = _f("00", "01") + _f("01", "12") + _f("38", guid) + _f("53", "704")
    if amount:
        p += _f("54", str(int(float(amount))))
    p += _f("58", "VN") + _f("59", "SHOP") + _f("60", "VIETNAM") + _f("62", _f("01", str(code)))
    p += "6304"
    return p + _crc(p)
