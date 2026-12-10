import unittest
from unittest.mock import Mock, patch

from Shiny import ShinyError
from core import database
from spiders.USGS.earthquake import USGSEarthquakeSpider


def atom_feed(entries):
    items = []
    for title, link, point, elev in entries:
        items.append(
            '<entry>'
            '<title>{title}</title>'
            '<link rel="alternate" type="text/html" href="{link}"/>'
            '<georss:point>{point}</georss:point>'
            '<georss:elev>{elev}</georss:elev>'
            '</entry>'.format(title=title, link=link, point=point, elev=elev)
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<feed xmlns="http://www.w3.org/2005/Atom" xmlns:georss="http://www.georss.org/georss">'
        + ''.join(items)
        + '</feed>'
    ).encode('utf-8')


class USGSEarthquakeTests(unittest.TestCase):
    def run_spider(self, payload):
        instance = USGSEarthquakeSpider()
        instance.fetch = Mock(return_value=payload)
        instance.record = Mock()
        instance.main()
        return instance

    def test_low_magnitude_earthquakes_clamp_level_to_minimum_one(self):
        cases = [
            ('M 2.8 - 5 km NE of Pasadena, CA', 1),
            ('M 3.5 - 10 km W of Malibu, CA', 1),
            ('M 3 - 4 km N of Los Angeles, CA', 1),
            ('M 4.2 - 12 km S of Ridgecrest, CA', 1),
            ('M 5.6 - 50 km E of Honshu, Japan', 2),
            ('M 6.8 - Kermadec Islands region', 3),
            ('M 7.4 - Off the coast of Chile', 4),
        ]
        for title, expected_level in cases:
            with self.subTest(title=title):
                payload = atom_feed([(
                    title,
                    'https://earthquake.usgs.gov/earthquakes/eventpage/test',
                    '34.05 -118.25',
                    '-10000',
                )])
                instance = self.run_spider(payload)
                instance.record.assert_called_once_with(expected_level, {
                    'title': 'USGS地震速报',
                    'link': 'https://earthquake.usgs.gov/earthquakes/eventpage/test',
                    'content': title,
                    'cover': '',
                    'location': '34.05 -118.25',
                    'depth': '-10000',
                })

    def test_empty_feed_does_not_submit_events(self):
        instance = self.run_spider(atom_feed([]))
        instance.record.assert_not_called()

    def test_create_event_logs_spider_name_and_level_on_shiny_error(self):
        with patch.object(database.shiny, 'add', side_effect=ShinyError('Shiny error: 事件缺少必要参数', code='missing_parameters')), \
                patch.object(database, 'Logger') as logger:
            database.create_event(1, {'title': 'test'}, 'USGSEarthquake', 'hash123')
        logger.error.assert_called_once()
        message = logger.error.call_args[0][0]
        self.assertIn('USGSEarthquake', message)
        self.assertIn('Level = 1', message)
        self.assertIn('事件缺少必要参数', message)


if __name__ == '__main__':
    unittest.main()
