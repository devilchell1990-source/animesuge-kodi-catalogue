import unittest
from resources.lib import episodes, custom

class EpisodeTests(unittest.TestCase):
    def test_slots(self):
        rows,more=episodes.slots({'total':'105','sub':'100'},page=3)
        self.assertEqual([r['number'] for r in rows],['101','102','103','104','105'])
        self.assertFalse(more)
        self.assertEqual(episodes.count({'type':'MOVIE'}),1)
        self.assertEqual(episodes.count({'total':'unknown'}),0)
    def test_local_path(self):
        for p in ['/media/episode.mkv',r'C:\Videos\episode.mp4','smb://server/library/episode.mkv','nfs://server/library/a.mp4','file:///home/me/a.mp4','special://home/media/video.mkv']:
            self.assertTrue(episodes.is_local_media(p),p)
        for p in ['https://example.com/watch.m3u8','http://localhost:8000/video','plugin://source/','ftp://source/episode.mp4','', 'relative.mp4','/a.mp4|Referer=evil']:
            self.assertFalse(episodes.is_local_media(p),p)
    def test_metadata_episodes(self):
        p=custom.new_provider('Sample','https://example.com/catalogue')
        p.update(media_id='id',episode_url='https://example.com/episodes/{id}?page={page}',episode_items='data.episodes',episode_number='number',episode_title='name',episode_language='language',episode_next='data.more')
        records,_=custom.fetch(p,transport=lambda *a,**k:{'data':[{'title':'Example','id':'abc / 1'}]})
        self.assertEqual(records[0]['external_id'],'abc / 1')
        def fake(url,**kw):
            self.assertIn('abc%20%2F%201?page=2',url)
            return {'data':{'episodes':[{'number':2,'name':'Second','language':'Japanese','player':'ignored','source_url':'ignored'}],'more':True}}
        out,more=custom.fetch_episodes(p,records[0]['external_id'],2,transport=fake)
        self.assertEqual(out,[{'number':'2','title':'Second','language':'Japanese'}])
        self.assertTrue(more)
    def test_token_cross_origin(self):
        p=custom.new_provider('Sample','https://example.com/catalogue')
        p.update(token='token',episode_url='https://other.example/episodes/{id}')
        with self.assertRaises(ValueError): custom.validate(p)
    def test_invalid_episode_mapping(self):
        p=custom.new_provider('Sample','https://example.com/catalogue')
        p.update(episode_url='https://example.com/episodes/{id}')
        with self.assertRaises(ValueError): custom.fetch_episodes(p,'',transport=lambda *a,**k:{})
        with self.assertRaises(ValueError): custom.fetch_episodes(p,'id',transport=lambda *a,**k:{'data':{}})
if __name__=='__main__': unittest.main()
