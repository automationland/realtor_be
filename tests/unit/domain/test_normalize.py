from decimal import Decimal

import pytest

from app.domain.services import normalize as N


@pytest.mark.parametrize(
    'raw,exp',
    [
        ('2 PHÒNG NGỦ', ('2PN', 2)),
        ('2BR', ('2PN', 2)),
        ('2PN+1', ('2PN+', 2)),
        ('1BR+1MR', ('1PN+', 1)),
        ('1 PHÒNG NGỦ +', ('1PN+', 1)),
        ('STU', ('Studio', 0)),
        ('Studio', ('Studio', 0)),
        ('LIỀN KỀ GÓC', ('Liền kề góc', None)),
        ('LIỀN KỀ ÁP XẺ KHE', ('Liền kề', None)),
        ('BIỆT THỰ SONG LẬP', ('Song lập', None)),
        ('SHOP VILLA', ('Shop villa', None)),
        ('TMDV', ('Shophouse', None)),
        ('DUPLEX 3 PHÒNG NGỦ', ('Duplex', 3)),
        ('ĐẤT NỀN', ('Đất nền', None)),
        ('River Pool', ('Khác', None)),
        ('', ('Khác', None)),
    ],
)
def test_unit_type(raw, exp):
    t, beds = N.unit_type(raw)
    assert (t.value, beds) == exp


def test_directions():
    assert N.directions('TÂY BẮC - ĐÔNG NAM') == ['Tây Bắc', 'Đông Nam']
    assert N.directions('Tây Bắc-Tây Nam') == ['Tây Bắc', 'Tây Nam']
    assert N.directions(None) == []


def test_project_key():
    assert N.project_key('IMPERIA OCEAN CITY - THE PARKLAND') == N.project_key('THE PARKLAND - IMPERIA OCEAN CITY')
    assert N.project_key('VINHOMES SÀI GÒN PARK') == N.project_key('Vinhomes Saigon Park')


def test_price_flag():
    assert N.price_flag(None, None, None) == 'missing'
    assert N.price_flag(1, None, Decimal(70)) == 'placeholder'
    assert N.price_flag(5_000_000_000, None, Decimal(70)) == 'ok'
    assert N.price_flag(5_000_000_000, 6_000_000_000, Decimal(70)) == 'early_gt_list'
    assert N.price_flag(50_000_000_000, None, Decimal(70)) == 'suspicious'


def test_excel_datetime_and_status():
    assert N.excel_datetime(46339.5).date().isoformat() == '2026-11-13'
    assert N.unit_status('Đang lock') == 'Đang lock'
    assert N.unit_status(None) == 'Còn hàng'
