from enum import StrEnum


class UnitType(StrEnum):
    STUDIO = 'Studio'
    PN1 = '1PN'
    PN1_PLUS = '1PN+'
    PN2 = '2PN'
    PN2_PLUS = '2PN+'
    PN3 = '3PN'
    PN3_PLUS = '3PN+'
    PN4 = '4PN'
    DUPLEX = 'Duplex'
    PENTHOUSE = 'Penthouse'
    SKY_VILLA = 'Sky Villa'
    OFFICETEL = 'Officetel'
    SHOPHOUSE = 'Shophouse'
    LIEN_KE = 'Liền kề'
    LIEN_KE_GOC = 'Liền kề góc'
    SONG_LAP = 'Song lập'
    DON_LAP = 'Đơn lập'
    SHOP_VILLA = 'Shop villa'
    DAT_NEN = 'Đất nền'
    OTHER = 'Khác'


LOW_RISE = frozenset(
    {UnitType.LIEN_KE, UnitType.LIEN_KE_GOC, UnitType.SONG_LAP, UnitType.DON_LAP, UnitType.SHOP_VILLA, UnitType.DAT_NEN}
)

DIRECTIONS = ('Bắc', 'Nam', 'Đông', 'Tây', 'Đông Bắc', 'Đông Nam', 'Tây Bắc', 'Tây Nam')


class UnitStatus(StrEnum):
    AVAILABLE = 'Còn hàng'
    LOCKED = 'Đang lock'
    DEPOSITED = 'Đã cọc'
    SOLD = 'Đã bán'
    STOPPED = 'Ngưng bán'


class PriceFlag(StrEnum):
    OK = 'ok'
    MISSING = 'missing'
    PLACEHOLDER = 'placeholder'
    SUSPICIOUS = 'suspicious'
    EARLY_GT_LIST = 'early_gt_list'


class VerifyStatus(StrEnum):
    UNVERIFIED = 'Chưa xác minh'
    VERIFIED = 'Đã xác minh'
    PROBLEM = 'Có vấn đề'
    RETIRED = 'Ngưng dùng'


class Source(StrEnum):
    VREB = 'VREB'
    HISALE = 'HiSale'
    SALEPRO = 'SalePro'
    VHUB = 'VHub'
    OWNER = 'Chủ nhà'
    OTHER = 'Khác'


class Category(StrEnum):
    APARTMENT = 'apartment'
    LOW_RISE = 'low_rise'
    SHOPHOUSE = 'shophouse'
    OTHER = 'other'


APARTMENT = frozenset(
    {
        UnitType.STUDIO,
        UnitType.PN1,
        UnitType.PN1_PLUS,
        UnitType.PN2,
        UnitType.PN2_PLUS,
        UnitType.PN3,
        UnitType.PN3_PLUS,
        UnitType.PN4,
        UnitType.DUPLEX,
        UnitType.PENTHOUSE,
        UnitType.SKY_VILLA,
        UnitType.OFFICETEL,
    }
)

CATEGORY_TYPES = {
    Category.APARTMENT: APARTMENT,
    Category.LOW_RISE: LOW_RISE,
    Category.SHOPHOUSE: frozenset({UnitType.SHOPHOUSE}),
    Category.OTHER: frozenset({UnitType.OTHER}),
}


def category_of(unit_type: str) -> Category:
    for cat, types in CATEGORY_TYPES.items():
        if unit_type in types:
            return cat
    return Category.OTHER


ACTIVE_STATUSES = (UnitStatus.AVAILABLE.value, UnitStatus.LOCKED.value)
