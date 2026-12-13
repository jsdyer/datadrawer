"""Check boundaries between integrations, follow-up ideas and automated suggestions."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from review_public_apis import decisions, host, load, make_index, review


class DirectoryReview(unittest.TestCase):
    def test_host_and_word_matches_are_hints_only(self):
        tools = [dict(id='abc', title='Train Journey', description='Passengers aboard trains')]
        tools += [dict(id=str(i), title='Books', description='Poetry') for i in range(15)]
        rows = [dict(id='rail', name='Train journey times', url='https://rail.example.org/',
                     status='up', auth='none', category='Travel')]
        result = review(json.dumps(rows).encode(), {'rail.example.org':['abc']}, {}, make_index(tools))
        self.assertFalse(result['pinned'])
        self.assertEqual(result['entries'][0]['decision'], 'check_host')
        self.assertEqual(result['entries'][0]['possible_matches'][0]['tool'], 'abc')
        self.assertNotIn('url', result['entries'][0])
        self.assertEqual(host('file:///tmp/test'), '')
        self.assertEqual(host('http://[invalid'), '')
        with self.assertRaises(ValueError):
            review(json.dumps(rows*2).encode(), {}, {})

    def test_choices_have_sources_and_remain_separate(self):
        data = ROOT/'web/data'
        choices = decisions()
        register = load(ROOT/'scripts/tool-sources.json')['tools']
        notes = [v for v in load(data/'companion-apis.json') if v.get('batch')=='public-apis-live']
        verified = {v['tool'] for v in notes}
        for v in notes:
            self.assertTrue(v['no_signup'])
            self.assertIn(v['name'], {s['name'] for s in register[v['tool']]['services']})
        self.assertEqual({v['tool'] for v in choices.values() if v['decision']=='feature'}, verified)
        self.assertTrue(all(v['tool'] in register or v['tool']=='datadrawer'
                            for v in choices.values() if v['decision']!='proposal'))
        for idea in load(data/'tool-proposals.json'):
            self.assertTrue(idea['documentation'].startswith('https://'))
            self.assertEqual(choices[idea['directory_id']]['decision'], 'proposal')
        for key, tool, host in [('nobel-prize','prizepaths','api.nobelprize.org'),
                                ('chess-com','openingdiary','api.chess.com')]:
            self.assertEqual(choices[key]['decision'], 'api')
            services = register[tool]['services']
            self.assertEqual([(s['host'],s['kind']) for s in services], [(host,'api')])
        launched = {s['tool']:s for s in load(data/'companion-apis.json') if s.get('batch')=='tool-launch'}
        self.assertIn('lichess-org/chess-openings/tree/', launched['openingdiary']['reference'])
        self.assertEqual(choices['open-guitar-chords']['decision'], 'file')
        self.assertEqual(register['chordsteps']['services'], [])
        self.assertEqual(register['pinballyears']['services'], [])
        self.assertEqual(choices['pinball-map']['decision'], 'proposal')
        self.assertEqual(choices['airnow']['decision'], 'registration')
        self.assertEqual(choices['phishin']['decision'], 'feature')
        self.assertEqual(choices['gutendex']['decision'], 'alternative')
