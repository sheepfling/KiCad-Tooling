"""Validate optional native net codes before consuming connectivity evidence."""

from xml.etree.ElementTree import Element


def validate_native_net_codes(nets: list[Element]) -> None:
    """Reject malformed or reused codes when the export supplies them.

    Older contract inputs may omit codes. Names remain the connectivity keys.
    """
    codes: set[int] = set()
    for net in nets:
        raw = net.get("code")
        if raw is None:
            continue
        if not raw.isascii() or not raw.isdecimal():
            raise ValueError(f"Invalid native net code {raw!r}")
        code = int(raw)
        if code in codes:
            raise ValueError(f"Duplicate native net code {code}")
        codes.add(code)
