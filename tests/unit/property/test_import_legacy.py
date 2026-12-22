from app.application.property.importing.legacy_excel import import_rows


class FakeUow:
    def __init__(self):
        self.projects = self
        self.units = self
        self.batches = self
        self.created: dict[str, int] = {}
        self.saved = []
        self.reports = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def commit(self):
        pass

    def resolve(self, draft):
        return self.created.setdefault(draft.key, len(self.created) + 1)

    def upsert_many(self, units):
        self.saved.extend(units)

    def hide_except(self, keep):
        self.kept = keep
        return 7

    def add(self, report, started_by):
        self.reports.append(report)


def row(project, code, source='HISALE', recorded=46339.5, price=5_000_000_000):
    return {
        'project': project,
        'code': code,
        'source': source,
        'type': '2PN',
        'area1': 70,
        'list_price': price,
        'status': 'Còn hàng',
        'recorded': recorded,
    }


def test_merges_same_project_across_sources_and_keeps_latest():
    uow = FakeUow()
    rows = [
        row('IMPERIA OCEAN CITY - THE PARKLAND', 'A1', 'SALEPRO', 46339.1),
        row('THE PARKLAND - IMPERIA OCEAN CITY', 'a1', 'HISALE', 46340.0),
        row('VINHOMES SÀI GÒN PARK', 'B1'),
        {'project': '', 'code': 'X'},
        row('VINHOMES SAIGON PARK', '', price=1),
    ]
    rep = import_rows(rows, 'f.xlsx', lambda: uow)
    assert rep.projects == 2
    assert rep.units == 2
    assert len(rep.errors) == 2
    assert rep.duplicates_merged == 1
    kept = {u.code: u for _, u in uow.saved}
    assert kept['a1'].source == 'HiSale'


def test_report_v2_columns_keep_source_label_prices_funds_and_drive_ids():
    uow = FakeUow()
    sheet_row = {
        **row('Alumi - Alluvia City', 'A1-05.07', source='VHUB'),
        'loan_price': 5_200_000_000,
        'tttd_price': 4_900_000_000,
        'funds': {'VHub - Quỹ chéo': 'x', 'VHub - Quỹ chung (QCK)': '  '},
        'last_seen': '06/12/2026 10:15',
        'keep': 'no',
        'drive_folder': 'https://drive.google.com/drive/u/0/folders/17LvJAVXRzgtjGhzAhJ1rLqwQJNRIW4oz',
        'project_drive': 'https://example.com/not-drive',
    }

    import_rows([sheet_row], 'bao-cao.xlsx', lambda: uow)

    unit = uow.saved[0][1]
    assert unit.source == 'VHub'
    assert (unit.loan_price, unit.tttd_price) == (5_200_000_000, 4_900_000_000)
    assert unit.fund_flags == {'VHub - Quỹ chéo': 'x'}
    assert unit.source_last_seen_at.strftime('%Y-%m-%d %H:%M') == '2026-12-06 10:15'
    assert unit.drive_folder_id == '17LvJAVXRzgtjGhzAhJ1rLqwQJNRIW4oz'
    assert unit.project_drive_id is None
    # "Giữ lại = no" is kept but hidden from search.
    assert unit.is_public is False


def test_rows_without_keep_value_stay_public():
    uow = FakeUow()
    import_rows([row('Alumi', 'A1-01.01')], 'x.xlsx', lambda: uow)
    assert uow.saved[0][1].is_public is True


def test_unit_on_several_platforms_keeps_every_platform_label():
    uow = FakeUow()
    rows = [
        row('Alumi', 'A3-15.04', source='HISALE', recorded=46339.5),
        row('Alumi', 'a3-15.04', source='SALEPRO', recorded=46340.5),
    ]

    report = import_rows(rows, 'x.xlsx', lambda: uow)

    assert len(uow.saved) == 1
    unit = uow.saved[0][1]
    assert unit.source == 'SalePro'
    assert unit.listed_on == ['HiSale', 'SalePro']
    assert report.hidden_missing == 0


def test_hide_missing_keeps_only_units_in_this_sheet_public():
    uow = FakeUow()

    report = import_rows([row('Alumi', 'A1-01.01')], 'x.xlsx', lambda: uow, hide_missing=True)

    assert uow.kept == [(1, 'A1-01.01')]
    assert report.hidden_missing == 7


def test_merged_unit_takes_drive_media_from_the_row_that_has_photos():
    uow = FakeUow()
    photos = {
        **row('Alluvia City', 'A1-05.07', source='HISALE', recorded=46339.5),
        'link': 'https://drive.google.com/drive/u/0/folders/17LvJAVXRzgtjGhzAhJ1rLqwQJNRIW4oz',
        'drive_folder': 'https://drive.google.com/drive/folders/1XpZPD9bVQFG4GUPhtlYmcUksGjhjY6vp',
        'drive_file': 'https://drive.google.com/file/d/1yZpp8p7_fbCueTZsLX6Jw8ygRFrDx_ks/view?usp=drivesdk',
        'drive_status': 'Có thư mục; SUCCESS',
    }
    newer_without_photos = {
        **row('Alluvia City', 'A1-05.07', source='SALEPRO', recorded=46340.5),
        'link': 'https://salepro.example/bang-gia',
        'drive_folder': 'https://drive.google.com/drive/folders/1A3b8QWkMcE9U-s8sAVoQTPtz12T-chgP',
        'drive_status': 'Có thư mục; NO_IMAGE',
    }

    import_rows([photos, newer_without_photos], 'x.xlsx', lambda: uow)

    unit = uow.saved[0][1]
    assert unit.source == 'SalePro'
    assert unit.drive_status == 'Có thư mục; SUCCESS'
    assert unit.drive_folder_id == '1XpZPD9bVQFG4GUPhtlYmcUksGjhjY6vp'
    assert unit.drive_file_id == '1yZpp8p7_fbCueTZsLX6Jw8ygRFrDx_ks'
    assert unit.source_drive_id == '17LvJAVXRzgtjGhzAhJ1rLqwQJNRIW4oz'
