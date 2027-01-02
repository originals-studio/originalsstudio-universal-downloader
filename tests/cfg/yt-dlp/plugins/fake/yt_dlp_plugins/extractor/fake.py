"""Stand-in for YouTube, used only by the tests."""
import os
from yt_dlp.extractor.common import InfoExtractor
from yt_dlp.utils import ExtractorError


class FakeTubeIE(InfoExtractor):
    _VALID_URL = r'https?://fake\.test/(?P<id>[\w-]+)'

    def _real_extract(self, url):
        i = self._match_id(url)
        b = os.environ['FAKE_BASE']
        if i == 'bot':
            raise ExtractorError("Sign in to confirm you're not a bot", expected=True)
        if i.startswith('adult'):  # only for someone it knows
            known = self._get_cookies(url).get('sid')
            if known and known.value == 'old':
                self.report_warning('The provided YouTube account cookies are no longer valid.')
            if not known or known.value == 'old' or i == 'adult-never':
                if i == 'adult-quiet':
                    self.report_warning('This video is age-restricted; some (or all) formats may be missing without authentication.')
                    return {'id': i, 'title': 'จำกัดอายุ', 'formats': []}
                raise ExtractorError('Sign in to confirm your age. This video may be inappropriate for some users.', expected=True)
        if i == 'plain':  # a site that hands over one file and says nothing about it
            return {'id': i, 'title': 'ไฟล์เดียว', 'url': f'{b}/plain.mp4', 'ext': 'mp4'}
        if i == 'plain-song':
            return {'id': i, 'title': 'เสียงเดียว', 'url': f'{b}/a.m4a', 'ext': 'm4a'}
        if i == 'untold':  # or several, by height only
            return {'id': i, 'title': 'ไม่บอกแบบ', 'formats': [{'format_id': str(h), 'url': f'{b}/{f}', 'ext': 'mp4', 'height': h} for h, f in ((480, 'missing.mp4'), (720, 'v720.mp4'), (1080, 'v1080.mp4'))]}
        if i == 'asks':  # what YouTube does when it takes the computer for a bot: a warning, and nothing to download
            self.report_warning('Sign in to confirm you’re not a bot. Use --cookies-from-browser')
            return {'id': i, 'title': 'ถาม', 'formats': []}
        if i == 'list':
            return self.playlist_result([self.url_result(f'https://fake.test/ep{n}', video_id=f'ep{n}', video_title=f'ตอนที่ {n}', duration=12) for n in range(1, 5)], 'list', 'เพลย์ลิสต์ทดสอบ')
        if i == 'beats':
            return self.playlist_result([self.url_result(f'https://fake.test/{n}', video_id=n, video_title=t, duration=40) for n, t in (('beat', 'Lo-fi Type Beat'), ('beat-told', 'Dark Trap Type Beat'))], 'beats', 'รวมบีต')
        long = i == 'long'
        v = lambda fid, f, w, h, c, br, **k: {'format_id': fid, 'url': f'{b}/{f}', 'ext': f.split('.')[-1], 'width': w, 'height': h, 'vcodec': c, 'acodec': 'none', 'fps': 30, 'tbr': br, **k}
        fmts = [
            v('136', 'v720.mp4', 1280, 720, 'avc1.64001f', 2000), v('137', 'v1080.mp4', 1920, 1080, 'avc1.640028', 4000),
            v('248', 'v1080.mp4', 1920, 1080, 'vp9', 4500), v('313', 'v2160.webm', 3840, 2160, 'vp9', 12000),
            v('337', 'v2160.webm', 3840, 2160, 'vp9.2', 15000, dynamic_range='HDR10'),
            {'format_id': '140', 'url': f'{b}/a.m4a', 'ext': 'm4a', 'vcodec': 'none', 'acodec': 'mp4a.40.2', 'abr': 129},
            {'format_id': '251-drc', 'url': f'{b}/missing', 'ext': 'webm', 'vcodec': 'none', 'acodec': 'opus', 'abr': 161},
            {'format_id': '251-dub', 'url': f'{b}/missing', 'ext': 'webm', 'vcodec': 'none', 'acodec': 'opus', 'abr': 170, 'language_preference': -1, 'language': 'es'},
            {'format_id': '251', 'url': f'{b}/a.webm', 'ext': 'webm', 'vcodec': 'none', 'acodec': 'opus', 'abr': 160, 'language_preference': 10, 'language': 'th'},
        ]
        if i.startswith(('beat', 'song')):
            fmts = [{'format_id': '251', 'url': f'{b}/beat.webm', 'ext': 'webm', 'vcodec': 'none', 'acodec': 'opus', 'abr': 130},
                    {'format_id': '140', 'url': f'{b}/beat.m4a', 'ext': 'm4a', 'vcodec': 'none', 'acodec': 'mp4a.40.2', 'abr': 129}]
            if i == 'beat-sized':  # as YouTube does: it says how large each stream is
                fmts = [{**f, 'filesize': os.path.getsize(os.path.join(os.environ.get('OL_MEDIA', '/tmp/ol-media'), f['url'].split('/')[-1]))} for f in fmts]
        if i == 'noh264':
            fmts = [f for f in fmts if f['format_id'] in ('313', '251')]
        if i.startswith('reel'):  # a picture that must be made anew, large enough to come in parts: slowly, or breaking off
            fmts = [v('308', f'{i}.webm', 2560, 1440, 'vp9', 30000), {'format_id': '251', 'url': f'{b}/a.webm', 'ext': 'webm', 'vcodec': 'none', 'acodec': 'opus', 'abr': 160}]
        if i.startswith('big'):  # one large plain file: on a normal server, one that serves slowly, one that ignores ranges
            fmts = [{'format_id': 'pcm', 'url': f'{b}/{i}.wav', 'ext': 'wav', 'vcodec': 'none', 'acodec': 'pcm_s24le', 'abr': 4608}]
        if i.startswith('cuts'):  # the light picture shows half as many frames; only one of the two in 'cuts-same'
            fmts = [v('299', 'cuts50.mp4', 1280, 720, 'avc1.64002a', 3000, fps=50), {'format_id': '251', 'url': f'{b}/a.webm', 'ext': 'webm', 'vcodec': 'none', 'acodec': 'opus', 'abr': 160}]
            if i == 'cuts':
                fmts[0]['filesize'] = 90_000_000
                fmts.append(v('160', 'cuts25.mp4', 256, 144, 'avc1.4d400c', 80, fps=25))
        if i == 'dead':
            fmts = [v('1', 'missing.mp4', 1280, 720, 'avc1', 100)]
        names = {'film': 'เบื้องหลังถ่ายโฆษณา วันแรกที่กองถ่ายริมถนน', 'tall': 'รีลแนวตั้ง 9:16', 'beat': '[FREE] Lo-fi Type Beat "ฝนตก"', 'beat-told': 'Dark Trap Type Beat 128 BPM F# Minor', **SONGS}
        dur = 7200 if long else 754 if i == 'film' else {'song-live': 55, 'song-long': 90}.get(i, 40) if i.startswith(('beat', 'song')) else 4 if i.startswith('reel') else 12
        if i == 'film':
            fmts += [{'format_id': f'sb{n}', 'format_note': 'storyboard', 'ext': 'mhtml', 'protocol': 'mhtml', 'url': f'{b}/sb{n}.jpg', 'vcodec': 'none', 'acodec': 'none',
                      'width': w, 'height': h, 'rows': 5, 'columns': 5, 'fps': 25 / dur, 'fragments': [{'url': f'{b}/sb{n}.jpg', 'duration': dur}]} for n, w, h in ((0, 320, 180), (1, 80, 45))]
        if i == 'tall':
            fmts = [{**f, 'width': 1080, 'height': 1920} if f.get('width') else f for f in fmts]
        pic = f'thumb-{i}.jpg' if i in ('film', 'tall', 'one') else 'thumb.jpg'
        subs = [{'ext': 'json3', 'url': f'{b}/subs.json3'}]
        return {'id': i, 'title': 'ทดสอบ: เสียง/ภาพ "4K" 50% | ตอน?' if i == 'clip' else names.get(i, f'คลิป {i}'), 'formats': fmts, 'duration': dur,
                'channel': 'Test Singer - Topic' if i == 'song' else 'Originals Test', 'upload_date': '20261201', 'license': 'Creative Commons Attribution license (reuse allowed)',
                'thumbnails': [{'url': f'{b}/{pic}', 'width': 1280, 'height': 720}, {'url': f'{b}/nothumb.jpg', 'width': 1920}],
                'chapters': [{'start_time': 0, 'end_time': 5, 'title': 'เปิดเรื่อง'}, {'start_time': 5, 'end_time': 12, 'title': 'เนื้อหา'}],
                'subtitles': {'th': subs}, 'automatic_captions': {'en': subs, 'th-orig': subs, 'th': subs}}


# ---- stand-ins for the searches and for Apple's catalogue

SONGS = {'song': 'Rainy Night', 'song-live': 'Test Singer - Rainy Night (Live)', 'song-long': 'Something Else'}


def rows(*ids):
    return [{'_type': 'url', 'ie_key': 'FakeTube', 'url': f'https://fake.test/{i}', 'id': i, 'title': SONGS.get(i, f'คลิป {i}'), 'duration': {'song': 40, 'song-live': 55}.get(i, 90),
             'channel': 'Test Singer - Topic' if i == 'song' else 'Originals Test'} for i in ids]


def found(self, query, n):
    return self.playlist_result([] if 'nothing' in query else rows('song-live', 'song-long', 'song'), query, query)


from yt_dlp.extractor.youtube import YoutubeSearchIE  # noqa: E402
YoutubeSearchIE._get_n_results = found


class FakeMusicIE(InfoExtractor):
    _VALID_URL = r'https://music\.youtube\.com/search\?q=(?P<id>[^#]+)'

    def _real_extract(self, url):
        q = self._match_id(url)
        return self.playlist_result([] if 'nothing' in q or 'Second' in q else [{k: v for k, v in e.items() if k in ('_type', 'url', 'id', 'title', 'ie_key')} for e in rows('song-live', 'song')], q, q)


try:
    import loader.apple
    loader.apple.API = loader.apple.WEB = os.environ.get('FAKE_BASE', '') + '/apple'
    real = loader.apple.is_link
    loader.apple.is_link = lambda u: real(u) or str(u).startswith(loader.apple.API)
except ImportError:
    pass
