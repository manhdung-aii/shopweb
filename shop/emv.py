"""Sinh payload QR EMVCo / Napas 247 (QR động: có số tiền + nội dung CK)."""

def _tlv(tag: str, value: str) -> str:
    return f"{tag}{len(value):02d}{value}"


def _crc16(data: str) -> str:
    crc = 0xFFFF
    for ch in data.encode("utf-8"):
        crc ^= ch << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return f"{crc:04X}"


def build_qr_payload(bin_code: str, acc_no: str, amount: int = 0,
                     note: str = "", bank_name: str = "") -> str:
    """Tạo payload QR Napas 247 chuẩn EMVCo."""
    bin_code = str(bin_code)
    acc_no = str(acc_no)
    info = _tlv("00", bin_code) + _tlv("01", acc_no)
    beneficiary = (
        _tlv("00", "A000000727")
        + _tlv("01", info)
        + _tlv("02", "QRIBFTTA")
    )
    parts = [
        _tlv("00", "01"),
        _tlv("01", "12" if amount > 0 else "11"),
        _tlv("38", beneficiary),
        _tlv("52", "7399"),
        _tlv("53", "704"),
    ]
    if amount > 0:
        parts.append(_tlv("54", str(int(amount))))
    parts.append(_tlv("58", "VN"))
    if note:
        parts.append(_tlv("62", _tlv("01", note[:25])))
    body = "".join(parts) + "6304"
    return body + _crc16(body)


if __name__ == "__main__":
    print(build_qr_payload("970454", "1899ZP26217M5868601", 50000, "NAP1AB12CD"))
