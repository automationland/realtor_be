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
    OWNER = 'Chủ nhà'
    OTHER = 'Khác'
