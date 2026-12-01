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
