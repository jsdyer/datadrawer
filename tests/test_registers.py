import sys
from pathlib import Path
import json
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from registers import HERE, split_charts, tool_register
from check_register import compare

class DirectoryTests(unittest.TestCase):
    def test_real_sources_and_pinned_proof(self):
        r=tool_register(json.loads((HERE/'tool-sources.json').read_text()))
        self.assertNotIn('datadrawer', r['tools'])
        self.assertGreaterEqual(r['reviewed_tools'],400)
        self.assertGreater(r['counts']['api']['tools'],200)
        self.assertTrue(any(r['host']=='firms.modaps.eosdis.nasa.gov' for r in r['tools']['firefootprints']['services']))
        self.assertFalse(any('opensky' in r['host'] for r in r['tools']['planehere']['services']))
        self.assertTrue(any('atmospheric models' in r['name'].lower() for r in r['tools']['weatherarchive']['services']))
        with self.assertRaises(ValueError):
            tool_register({'tools':{'datadrawer':{}}})

    def test_reused_files_and_additional_queries_do_not_inflate_api_counts(self):
        from urllib.parse import urlsplit
        tools=tool_register(json.loads((HERE/'tool-sources.json').read_text()))['tools']
        notes=json.loads((HERE.parent/'web/data/companion-apis.json').read_text())
        files={(s['tool'],urlsplit(s['endpoint']).hostname) for s in notes}
        for tool,host in [('airpair','archive-api.open-meteo.com'),('priceatlas','www150.statcan.gc.ca'),
                          ('releasereceipt','www150.statcan.gc.ca'),('sunledger','re.jrc.ec.europa.eu')]:
            matches=[s for s in tools[tool]['services'] if s['kind']=='api' and s['host']==host]
            self.assertEqual(len(matches),1)
            self.assertIn((tool,host),files)
        for tool,host in [('sciencearcade','archive.stsci.edu'),('weatherarchive','climate.weather.gc.ca'),
                          ('airpair','cwfis.cfs.nrcan.gc.ca'),('airpair','data-donnees.az.ec.gc.ca'),
                          ('govtrackercensus','coolcode.ca'),('shopfrontdiary','coolcode.ca')]:
            self.assertIn((tool,host),files)
            self.assertFalse(any(s['host']==host for s in tools[tool]['services']))

    def test_historical_editions_keep_files_embeds_and_reports_separate(self):
        from urllib.parse import urlsplit
        tools = tool_register(json.loads((HERE/'tool-sources.json').read_text()))['tools']
        notes = json.loads((HERE.parent/'web/data/companion-apis.json').read_text())
        for slug,host,kind in [
            ('workplacesafety','data.ontario.ca','api'),
            ('workplacesafety','www.worksafebc.com','file'),
            ('webhistory','cdn.httparchive.org','feed'),
            ('mapeditions','topomaps.scholarsportal.info','file'),
            ('wordtimeline','books.google.com','file'),
        ]:
            sources = [r for r in notes if r['tool']==slug and urlsplit(r['endpoint']).hostname==host]
            self.assertTrue(any(r.get('kind')==kind and r.get('no_signup') for r in sources))
            for r in sources:
                self.assertIn('/blob/'+tools[slug]['revision']+'/',r['reference'])
            active = [r['kind'] for r in tools[slug]['services'] if r['host']==host]
            self.assertEqual(active,[] if kind=='file' else [kind])

    def test_sky_wheel_has_no_target_catalogue(self):
        register=tool_register(json.loads((HERE/'tool-sources.json').read_text()))
        sky=register['tools']['skygeometry']
        self.assertEqual(sky['url'],'/skygeometry/')
        self.assertFalse(any('targettool' in item['host'] for item in sky['services']))
        notes=json.loads((HERE.parent/'web/data/companion-apis.json').read_text())
        for item in notes:
            if item['tool']=='skygeometry':
                self.assertNotIn('view=variables',item.get('view',''))
                self.assertNotIn('targettool',item.get('endpoint',''))

    def test_matching_and_anonymous_access_are_specific_to_the_input(self):
        notes=json.loads((HERE.parent/'web/data/companion-apis.json').read_text())
        known={s['name'] for s in notes if s.get('no_signup') is True}
        self.assertIn('Internet Archive · Live Music Archive',known)
        self.assertIn('GBIF · occurrence counts by year',known)
        self.assertNotIn('setlist.fm · concert setlists',known)
        self.assertNotIn('IUCN Red List · global categories',known)
        direct, refs, pending=split_charts({},dict(active=[],candidates=[],awaiting_first_capture=[]))
        self.assertEqual(direct['counts']['apis'],0)
        self.assertTrue(any(s['chart']=='compare-places/?topic=crops' for s in refs['saved_series']))

    def test_shared_chart_counts_once_and_feeds_are_separate(self):
        c={'id':'shared'}
        rows=[{'name':n,'collections':[dict(c)]} for n in ['API 1','API 2','BGS earthquake GeoRSS']]
        direct, refs, pending=split_charts({'shared':dict(method='open', charts=7)},dict(active=rows,candidates=['Idea'],awaiting_first_capture=[]))
        self.assertEqual(direct['counts'],dict(apis=2,collections=1,wall_cards=7,wall_apis=2))
        self.assertEqual(len(refs['other_inputs']),1)
        self.assertEqual(pending['candidates'],['Idea'])
        self.assertNotIn('candidates',direct)
        self.assertNotIn('companion_tools',direct)

    def test_new_or_changed_code_gets_reviewed(self):
        review=dict(reviewed='2026-12-01',tools=dict(existing=dict(revision='aaa'),old={}))
        updates=compare(review,[dict(id=k) for k in ('new','datadrawer','existing')],dict(existing=dict(date='2026-12-03',url='commit/bbb')))
        self.assertEqual(updates,{'New tools':['new'],'Retired tools':['old'],'Changed tools':['existing']})
