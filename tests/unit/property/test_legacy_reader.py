import openpyxl
import pytest

from app.infrastructure.excel.legacy_reader import read_sheet

COLUMNS = {
    'source': ('Nguồn',),
    'code': ('Mã căn',),
    'link': ('Link quỹ căn / bảng giá', 'Link bảng giá web nguồn*'),
    'last_seen': ('Lần cuối thấy trên nguồn*',),
    'price': ('Giá vay (VNĐ)',),
}


def _sheet(tmp_path, head, *rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Chi_tiet_quy_can'
    ws.append(head)
    for r in rows:
        ws.append(r)
    path = tmp_path / 'r.xlsx'
    wb.save(path)
    return str(path)


def test_renamed_and_prefixed_headers_and_fund_columns_are_read(tmp_path):
    path = _sheet(
        tmp_path,
        [
            'Nguồn',
            'Mã căn',
            'Link bảng giá web nguồn (Sàn ngoài)',
            'Lần cuối thấy trên nguồn (giờ VN)',
            'SalePro - Quỹ chéo',
        ],
        ['SALEPRO', 'A1-01', 'https://x.vn/a', '06/12/2026', 'x'],
        [None, None, None, None, None],
    )

    rows = list(read_sheet(path, 'Chi_tiet_quy_can', COLUMNS, prefixes={'funds': ('SalePro - ',)}))

    assert rows == [
        {
            'source': 'SALEPRO',
            'code': 'A1-01',
            'link': 'https://x.vn/a',
            'last_seen': '06/12/2026',
            'funds': {'SalePro - Quỹ chéo': 'x'},
        }
    ]


def test_missing_required_column_is_reported(tmp_path):
    path = _sheet(tmp_path, ['Nguồn'], ['SALEPRO'])
    with pytest.raises(ValueError, match='Mã căn'):
        list(read_sheet(path, 'Chi_tiet_quy_can', COLUMNS, required=frozenset({'code'})))
