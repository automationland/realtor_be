REGIONS: dict[str, tuple[float, float, float, float]] = {
    'TP.HCM': (106.30, 10.30, 107.65, 11.55),
    'Hà Nội': (105.25, 20.55, 106.05, 21.40),
    'Đà Nẵng': (107.20, 14.90, 108.80, 16.25),
    'Hải Phòng': (106.00, 20.50, 107.15, 21.20),
    'Quảng Ninh': (106.50, 20.70, 108.10, 21.70),
    'Khánh Hòa': (108.60, 11.20, 109.50, 12.90),
    'Phú Quốc': (103.80, 9.95, 104.15, 10.50),
    'Đồng Nai': (106.70, 10.50, 107.60, 11.80),
    'Hưng Yên': (105.85, 20.30, 106.65, 21.05),
    'Thanh Hóa': (104.35, 19.25, 106.10, 20.70),
    'Nghệ An': (103.85, 18.55, 105.85, 20.00),
    'Huế': (107.00, 15.95, 108.25, 16.80),
}

_PLACE_REGION = {
    'Thủ Đức': 'TP.HCM',
    'Bình Dương': 'TP.HCM',
    'Vũng Tàu': 'TP.HCM',
    'Bà Rịa': 'TP.HCM',
    'Sài Gòn': 'TP.HCM',
    'TP.HCM': 'TP.HCM',
    'Hà Nội': 'Hà Nội',
    'Đà Nẵng': 'Đà Nẵng',
    'Hải Phòng': 'Hải Phòng',
    'Hạ Long': 'Quảng Ninh',
    'Quảng Ninh': 'Quảng Ninh',
    'Nha Trang': 'Khánh Hòa',
    'Khánh Hòa': 'Khánh Hòa',
    'Phú Quốc': 'Phú Quốc',
    'Đồng Nai': 'Đồng Nai',
    'Long An': 'TP.HCM',
    'Hưng Yên': 'Hưng Yên',
    'Thanh Hóa': 'Thanh Hóa',
    'Nghệ An': 'Nghệ An',
    'Huế': 'Huế',
}


def region_of(location_text: str | None) -> tuple[str, tuple[float, float, float, float]] | None:
    if not location_text:
        return None
    if location_text.startswith('quận '):
        name = 'TP.HCM'
    else:
        name = _PLACE_REGION.get(location_text)
    return (name, REGIONS[name]) if name else None
