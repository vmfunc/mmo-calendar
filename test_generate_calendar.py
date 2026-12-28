import unittest
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, timezone
from bs4 import BeautifulSoup
import generate_calendar as g

SCHEDULE = 'From Wednesday, November 18, 2026 at 12:00 a.m. (PST) to Wednesday, December 9, 2026 at 6:59 a.m. (PST)'
HTML = '<h4>Event Schedule</h4><p>' + SCHEDULE + '</p>'
POST = datetime(2026, 11, 11, 8, tzinfo=timezone.utc)
TITLE = 'FINAL FANTASY XIV x FINAL FANTASY XVI Crossover Event Returns!'

class Response:
    def __init__(self, text='', data=None, status_code=200, headers=None):
        self.text, self.data = text, data
        self.status_code, self.headers = status_code, headers or {}
    def json(self): return self.data

class ScheduleTests(unittest.TestCase):
    def parse(self, html): return g.extract_inline_schedule(BeautifulSoup(html, 'html.parser'))
    def events(self, html, special=None, title=TITLE):
        item = {'title': title, 'url': 'https://example.test/topic', 'time': POST.isoformat()}
        def get(url):
            if '/news/topics' in url: return Response(data=[item])
            if '/news/maintenance' in url: return Response(data=[])
            if url == item['url']: return Response(text=html)
            raise AssertionError('unexpected URL: ' + url)
        with patch.object(g, 'get', side_effect=get), patch.object(g, 'extract_dates_from_lodestone_page', return_value=special or (None, None)):
            return g.get_ffxiv_events()[0]
    def test_actual_lodestone_markup(self):
        html = (Path(__file__).parent / "tests/fixtures/ffxiv_xvi_schedule.html").read_text()
        self.assertEqual(self.parse(html), self.parse(HTML))
        ev = self.events(html)
        self.assertEqual(ev.decoded("dtend"), datetime(2026,12,9,14,59,tzinfo=timezone.utc))
    def test_pst(self):
        self.assertEqual(self.parse(HTML), (datetime(2026,11,18,8,tzinfo=timezone.utc), datetime(2026,12,9,14,59,tzinfo=timezone.utc)))
    def test_pdt(self):
        self.assertEqual(self.parse(HTML.replace('PST','PDT'))[0].hour, 7)
    def test_unsupported_timezone(self):
        self.assertEqual(self.parse(HTML.replace('PST','EST')), (None,None))
    def test_label_required(self):
        self.assertEqual(self.parse('<p>'+SCHEDULE+'</p>'), (None,None))
    def test_multiple_windows_rejected(self):
        self.assertEqual(self.parse(HTML+'<p>'+SCHEDULE+'</p>'), (None,None))
    def test_multiple_labels_rejected(self):
        self.assertEqual(self.parse(HTML+HTML), (None,None))
    def test_reversed_rejected(self):
        self.assertEqual(self.parse(HTML.replace('December 9','November 9')), (None,None))
    def test_next_heading_boundary(self):
        self.assertEqual(self.parse('<h4>Event Schedule</h4><h4>Other</h4><p>'+SCHEDULE+'</p>'), (None,None))
    def test_integration_uid_preserved(self):
        ev = self.events(HTML+'<a href="https://sqex.to/foo">special site</a>')
        self.assertEqual(ev.decoded('dtstart'), self.parse(HTML)[0])
        self.assertEqual(ev.decoded('dtend'), self.parse(HTML)[1])
        self.assertEqual(str(ev['uid']), g.stable_uid('ffxiv', '[FFXIV] '+TITLE+str(POST)))
        self.assertIn(b'DTEND:20261209T145900Z', ev.to_ical())
    def test_ambiguous_preserves_fallback(self):
        ev = self.events(HTML+HTML)
        self.assertEqual(ev.decoded('dtstart'), POST)
        self.assertEqual(ev.decoded('dtend'), POST+g.timedelta(days=14))
    def test_special_page_precedence_unchanged(self):
        dates = (POST, POST+g.timedelta(days=5))
        ev = self.events(HTML+'<a href="/lodestone/special/2026/test/">special</a>', dates)
        self.assertEqual(ev.decoded('dtstart'), POST)
        self.assertEqual(ev.decoded('dtend'), dates[1])
    def test_title_uid_preserved(self):
        title = 'Event Begins November 18!'
        ev = self.events(HTML, title=title)
        old_start = g.extract_date_from_title(title, POST)
        self.assertEqual(str(ev['uid']), g.stable_uid('ffxiv','[FFXIV] '+title+str(old_start)))



class OfficialScheduleTests(unittest.TestCase):
    host = 'https://na.finalfantasyxiv.com'
    hunt = host + '/lodestone/topics/detail/ff9a765a27236b66f516cac46a8eb33fab7930a3'
    maintenance = host + '/lodestone/news/detail/c10fb67533654a9a47542ed176cb5a7293a87b5e'
    special = host + '/lodestone/special/mogmog-collection/202612/v261tbo7cq'
    short = 'https://sqex.to/8g5ws'
    crossover = host + '/lodestone/topics/detail/44d7f515b6157602c144c5dba37a110bdecda702'
    starlight = host + '/lodestone/topics/detail/e49cb16993867b4bea7624e0ffe3a94a7fd3aca8'
    starlight_page = host + '/lodestone/special/2026/Starlight_Celebration/bifk4jh2td'
    starlight_short = 'https://sqex.to/T0SVk'
    fantasian = host + '/lodestone/topics/detail/6b2b9e6e614b2c4d77f23bdfdab74974955204ef'
    starlight_title = 'Starlight Celebration Begins December 17!'
    heavensturn = host + '/lodestone/topics/detail/2e19a89f95756a700ce0de0b714f5fb48f5df7d2'
    heavensturn_page = host + '/lodestone/special/2027/Heavensturn/4rj8dnb7sb'
    heavensturn_short = 'https://sqex.to/QrHdX'
    heavensturn_title = 'Heavensturn Begins on December 31!'

    @staticmethod
    def fixture(name):
        return (Path(__file__).parent / 'tests' / 'fixtures' / ('ffxiv_' + name + '_schedule.html')).read_text()

    def test_generator_preserves_published_uids_and_uses_official_ranges(self):
        topics = [
            dict(title=TITLE, url=self.crossover, time=POST.isoformat()),
            dict(title='Moogle Treasure Trove - The Second Hunt for Astronomy Commences December 1!',
                 url=self.hunt, time='2026-11-24T08:00:00Z'),
            dict(title=self.starlight_title, url=self.starlight, time='2026-12-10T08:00:00Z'),
            dict(title=self.heavensturn_title, url=self.heavensturn, time='2026-12-25T08:00:00Z'),
            dict(title='FANTASIAN Neo Dimension Collaboration Items Return!',
                 url=self.fantasian, time='2026-12-04T08:00:00Z', description='Store items.'),
        ]
        maintenance = [dict(title='All Worlds Maintenance (Nov. 30)', url=self.maintenance,
                            time='2026-11-26T08:45:00Z')]
        redirect = Response()
        redirect.status_code = 302
        redirect.headers = {'Location': self.special}

        def get(url, **kwargs):
            if '/news/topics' in url:
                return Response(data=topics)
            if '/news/maintenance' in url:
                return Response(data=maintenance)
            if url == self.short:
                self.assertEqual(kwargs, {'allow_redirects': False})
                return redirect
            if url == self.starlight:
                return Response(text=self.starlight_topic_html(self.starlight_short))
            if url == self.starlight_short:
                self.assertEqual(kwargs, {'allow_redirects': False})
                return Response(status_code=302, headers={'Location': self.starlight_page})
            if url == self.starlight_page:
                self.assertEqual(kwargs, {'allow_redirects': False})
                return Response(text=self.fixture('starlight'))
            if url == self.heavensturn:
                return Response(text=self.heavensturn_topic_html(self.heavensturn_short))
            if url == self.heavensturn_short:
                self.assertEqual(kwargs, {'allow_redirects': False})
                return Response(status_code=302, headers={'Location': self.heavensturn_page})
            if url == self.heavensturn_page:
                self.assertEqual(kwargs, {'allow_redirects': False})
                return Response(text=self.fixture('heavensturn'))
            name = {self.hunt: 'topic', self.special: 'hunt',
                    self.maintenance: 'maint', self.crossover: 'xvi',
                    self.fantasian: 'fantasian'}[url]
            return Response(text=self.fixture(name))

        with patch.object(g, 'get', side_effect=get):
            events = g.get_ffxiv_events()
        self.assertCountEqual([str(e['url']) for e in events],
                              [self.hunt, self.maintenance, self.crossover, self.starlight, self.heavensturn, self.fantasian])
        expected = {
            self.hunt: ('2041fe01961b', '20261201T080000Z', '20270112T075900Z'),
            self.maintenance: ('09683dc7e25f', '20261201T060000Z', '20261201T100000Z'),
            self.crossover: ('3108d0da2fdf', '20261118T080000Z', '20261209T145900Z'),
            self.starlight: ('d7cb5478bc66', '20261217T080000Z', '20261231T145900Z'),
            self.heavensturn: ('f46636c2d20c', '20261231T150000Z', '20270118T145900Z'),
            self.fantasian: ('9bda3503bda8', '20261204T080000Z', '20270404T070000Z'),
        }
        for e in events:
            uid, start, end = expected[str(e['url'])]
            self.assertEqual(str(e['uid']), uid + '@mmo-calendar')
            self.assertIn(('DTSTART:'+start).encode(), e.to_ical())
            self.assertIn(('DTEND:'+end).encode(), e.to_ical())

            if str(e['url']) == self.fantasian:
                self.assertEqual(str(e['description']),
                                 'Store items.\n\nStore availability start and end times are approximate.')

    def test_store_availability_requires_one_fully_timed_range(self):
        html = self.fixture('fantasian')
        range_paragraph = str(BeautifulSoup(html, 'html.parser').find('p'))
        cases = {
            'missing first timezone': html.replace(' (PST)', ''),
            'missing last timezone': html.replace(' (PDT)', ''),
            'multiple fully timed ranges': html.replace('</div>', range_paragraph + '</div>'),
            'second incomplete range': html.replace('</div>', range_paragraph.replace(' (PDT)', '') + '</div>'),
            'unrelated heading': html.replace('Item Availability Period', 'Other Details'),
            'outside article': html.replace('news__detail__wrapper', 'sidebar'),
        }
        for label, markup in cases.items():
            with self.subTest(label=label):
                self.assertEqual(g.extract_store_availability(BeautifulSoup(markup, 'html.parser')),
                                 (None, None, ''))

    @staticmethod
    def starlight_topic_html(href):
        return ('<div class="news__detail__wrapper">'
                f'<p><a href="{href}">Read on for details</a></p></div>')

    def starlight_event(self, href, page_response):
        item = dict(title=self.starlight_title, url=self.starlight, time='2026-12-10T08:00:00Z')

        def get(url, **kwargs):
            if '/news/topics' in url:
                return Response(data=[item])
            if '/news/maintenance' in url:
                return Response(data=[])
            if url == self.starlight:
                return Response(text=self.starlight_topic_html(href))
            if url in (self.starlight_short, self.starlight_page):
                self.assertEqual(kwargs, {'allow_redirects': False})
                return page_response
            raise AssertionError(f'unexpected fetch: {url}')

        with patch.object(g, 'get', side_effect=get):
            event, = g.get_ffxiv_events()
        self.assertEqual(str(event['uid']), 'd7cb5478bc66@mmo-calendar')
        return event.to_ical()

    def test_starlight_direct_page_uses_explicit_timezone(self):
        event = self.starlight_event(self.starlight_page, Response(text=self.fixture('starlight')))
        self.assertIn(b'DTSTART:20261217T080000Z', event)
        self.assertIn(b'DTEND:20261231T145900Z', event)

    def test_starlight_bad_sources_keep_the_original_fallback(self):
        html = self.fixture('starlight')
        cases = {
            'invalid time zone': (self.starlight_page, Response(text=html.replace('(PST)', '(EST)'))),
            'conflicting periods': (self.starlight_page, Response(text=html + html.replace('6:59', '7:59'))),
            'offsite redirect': (self.starlight_short, Response(
                status_code=302, headers={'Location': self.starlight_page.replace('.com/', '.example/')})),
            'second redirect': (self.starlight_page, Response(
                status_code=302, headers={'Location': self.starlight_page + '/other'}, text=html)),
        }
        for label, (href, response) in cases.items():
            with self.subTest(label=label):
                event = self.starlight_event(href, response)
                self.assertIn(b'DTSTART:20261217T000000Z', event)
                self.assertIn(b'DTEND:20261231T000000Z', event)

    @staticmethod
    def heavensturn_topic_html(href):
        return ('<div class="news__detail__wrapper">'
                f'<p><a href="{href}">Read on</a><span> for details.</span></p></div>')

    def heavensturn_event(self, href, page_response):
        item = dict(title=self.heavensturn_title, url=self.heavensturn, time='2026-12-25T08:00:00Z')

        def get(url, **kwargs):
            if '/news/topics' in url:
                return Response(data=[item])
            if '/news/maintenance' in url:
                return Response(data=[])
            if url == self.heavensturn:
                return Response(text=self.heavensturn_topic_html(href))
            if url in (self.heavensturn_short, self.heavensturn_page):
                self.assertEqual(kwargs, {'allow_redirects': False})
                return page_response
            raise AssertionError(f'unexpected fetch: {url}')

        with patch.object(g, 'get', side_effect=get):
            event, = g.get_ffxiv_events()
        self.assertEqual(str(event['uid']), 'f46636c2d20c@mmo-calendar')
        return event.to_ical()

    def test_heavensturn_direct_page_uses_explicit_timezone(self):
        event = self.heavensturn_event(self.heavensturn_page, Response(text=self.fixture('heavensturn')))
        self.assertIn(b'DTSTART:20261231T150000Z', event)
        self.assertIn(b'DTEND:20270118T145900Z', event)

    def test_heavensturn_bad_sources_keep_the_original_fallback(self):
        html = self.fixture('heavensturn')
        cases = {
            'invalid time zone': (self.heavensturn_page, Response(text=html.replace('(PST)', '(EST)'))),
            'conflicting periods': (self.heavensturn_page, Response(text=html + html.replace('6:59', '7:59'))),
            'wrong seasonal redirect': (self.heavensturn_short, Response(
                status_code=302, headers={'Location': self.starlight_page})),
            'offsite redirect': (self.heavensturn_short, Response(
                status_code=302, headers={'Location': self.heavensturn_page.replace('.com/', '.example/')})),
            'second redirect': (self.heavensturn_page, Response(
                status_code=302, headers={'Location': self.heavensturn_page + '/other'}, text=html)),
        }
        for label, (href, response) in cases.items():
            with self.subTest(label=label):
                event = self.heavensturn_event(href, response)
                self.assertIn(b'DTSTART:20261231T000000Z', event)
                self.assertIn(b'DTEND:20270114T000000Z', event)

    def test_foreign_redirect_rejected(self):
        redirect = Response()
        redirect.status_code = 302
        redirect.headers = {'Location': self.special.replace('.com/', '.example/')}
        with patch.object(g, 'get', return_value=redirect) as get:
            self.assertIsNone(g.moogle_page_url(self.short))
            get.assert_called_once_with(self.short, allow_redirects=False)

    def test_conflicting_moogle_periods_rejected(self):
        html = self.fixture('hunt')
        html += html.replace('January 11', 'January 12')
        self.assertEqual(g.extract_moogle_schedule(BeautifulSoup(html, 'html.parser')), (None, None))

    def test_multiple_maintenance_windows_rejected(self):
        html = self.fixture('maint').replace('[Affected Service]', 'Dec. 3, 2026 1:00 p.m. '
                                             'to Dec. 3, 2026 3:00 p.m. (PST)<br>[Affected Service]')
        self.assertEqual(g.extract_maintenance_schedule(BeautifulSoup(html, 'html.parser')), (None, None))

    def test_maintenance_without_a_signed_time_keeps_previous_dates(self):
        item = dict(title='Maintenance', url=self.maintenance, time=POST.isoformat())
        def get(url):
            if url == self.maintenance:
                return Response(text=self.fixture('maint').replace('(PST)', '(EST)'))
            return Response(data=[item] if '/news/maintenance' in url else [])
        with patch.object(g, 'get', side_effect=get):
            ev, = g.get_ffxiv_events()
        self.assertEqual(ev.decoded('dtstart'), POST)
        self.assertEqual(ev.decoded('dtend'), POST + g.timedelta(hours=6))
        self.assertEqual(str(ev['uid']), g.stable_uid('ffxiv-maint', '[FFXIV] Maintenance'+str(POST)))


if __name__ == '__main__':
    unittest.main()
