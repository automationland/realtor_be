import httpx

from app.application.media.unit_posters import Candidate, ImageFacts, UnitTarget, find_poster, judge
from app.infrastructure.drive.public_drive import DriveUnavailable, PublicDrive

TARGET = UnitTarget(unit_id=1, project_id=2, code='A1-05.07', folder_id='folder', main_file_id='main')


def cand(file_id, white, text=None, w=1000, h=1500):
    return Candidate(file_id, file_id, b'', ImageFacts(w, h, white, text))


class FakeDrive:
    def __init__(self, files, fail=()):
        self.files, self.fail = files, set(fail)

    def list_files(self, folder_id):
        if folder_id in self.fail:
            raise DriveUnavailable('folder 404')
        return self.files

    def image(self, file_id, width=1600):
        if file_id in self.fail:
            raise DriveUnavailable('image 404')
        return file_id.encode()


def test_price_table_with_the_unit_code_loses_to_the_colour_poster():
    table = cand('table', 0.7, 'BANG TINH GIA A1-05.07 Giá TTS')
    poster = cand('poster', 0.03, 'A1-05-07 TỔNG GIÁ 8.172 tỷ')
    render = cand('render', 0.01, 'ALLUVIA CITY')

    picked, unsure = judge([table, render, poster], 'A1-05.07')

    assert picked is poster
    assert unsure == []


def test_colour_images_without_ocr_signal_go_to_the_vision_check_portrait_first():
    wide = cand('wide', 0.02, 'no text', w=1600, h=900)
    tall = cand('tall', 0.05, None, w=1000, h=1800)

    picked, unsure = judge([wide, tall, cand('table', 0.8, 'A1-05.07')], 'A1-05.07')

    assert picked is None
    assert [c.file_id for c in unsure] == ['tall', 'wide']


def facts_by_name(table):
    return lambda data: table[data.decode()]


def test_find_poster_adds_the_main_file_and_asks_ai_only_when_ocr_is_unsure():
    drive = FakeDrive([('render', 'a.jpg'), ('doc', 'policy.pdf')])
    facts = facts_by_name({'render': ImageFacts(1600, 900, 0.01, ''), 'main': ImageFacts(1000, 1500, 0.04, 'Masteri')})
    asked = []

    def ai(data, code):
        asked.append(data.decode())
        return data == b'main'

    result = find_poster(TARGET, drive, facts, ai)

    assert result.status == 'poster'
    assert (result.poster.file_id, result.via, result.files_seen) == ('main', 'ai', 2)
    assert asked == ['main']


def test_find_poster_without_ai_reports_none_and_keeps_going_past_broken_files():
    drive = FakeDrive([('render', 'a.jpg'), ('gone', 'b.png')], fail={'gone'})
    facts = facts_by_name({'render': ImageFacts(1600, 900, 0.01, ''), 'main': ImageFacts(1000, 1400, 0.6, 'x')})

    result = find_poster(TARGET, drive, facts)

    assert result.status == 'none'
    assert result.files_seen == 3
    assert any('gone' in n for n in result.notes)


def test_unreadable_folder_and_no_main_file_is_an_error():
    t = UnitTarget(1, 2, 'X1', 'folder', None)
    result = find_poster(t, FakeDrive([], fail={'folder'}), facts_by_name({}))
    assert result.status == 'error'


HTML = (
    '<div class="flip-entry" id="entry-FILE1aaaaaaaaaaaaaaaaaaaa" tabindex="0"><div class="flip-entry-info">'
    '<a href="https://drive.google.com/file/d/FILE1aaaaaaaaaaaaaaaaaaaa/view"><div>x</div></a>'
    '<div class="flip-entry-title">image_01.jpg</div></div></div>'
    '<div class="flip-entry" id="entry-SUBFOLDERaaaaaaaaaaaaaaaa" tabindex="0"><div class="flip-entry-info">'
    '<a href="https://drive.google.com/drive/folders/SUBFOLDERaaaaaaaaaaaaaaaa"><div>x</div></a>'
    '<div class="flip-entry-title">old</div></div></div>'
)


def test_public_drive_lists_only_files_and_rejects_non_images():
    def handler(request):
        if 'embeddedfolderview' in str(request.url):
            return httpx.Response(200, text=HTML)
        return httpx.Response(200, text='<html>', headers={'content-type': 'text/html'})

    drive = PublicDrive(httpx.Client(transport=httpx.MockTransport(handler)), retries=0)

    assert drive.list_files('f') == [('FILE1aaaaaaaaaaaaaaaaaaaa', 'image_01.jpg')]
    try:
        drive.image('FILE1aaaaaaaaaaaaaaaaaaaa')
    except DriveUnavailable:
        pass
    else:
        raise AssertionError('a non-image reply must raise')
