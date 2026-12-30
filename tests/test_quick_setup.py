import unittest
from resources.lib import custom
class QuickSetupTests(unittest.TestCase):
    def test_nested_response(self):
        data={'data':{'Page':{'media':[{'id':123,'title':{'english':'Example title','romaji':'Example'},'coverImage':{'large':'https://example.com/poster.jpg'},'episodes':12,'format':'TV','stream':'ignore'}],'pageInfo':{'hasNextPage':True}}}}
        m,preview=custom.detect_mapping(data)
        self.assertEqual(m['items'],'data.Page.media')
        self.assertEqual(m['title'],'title.english|title.romaji|title.native')
        self.assertEqual(m['total'],'episodes')
        self.assertEqual(m['image'],'coverImage.large')
        self.assertEqual(m['next'],'data.Page.pageInfo.hasNextPage')
        self.assertEqual(preview,['Example title'])
        self.assertNotIn('stream',m)
    def test_root_array(self):
        m,preview=custom.detect_mapping([{'name':'Example','episode_count':3}])
        self.assertEqual(m['items'],'')
        self.assertEqual(m['title'],'name')
        self.assertEqual(preview,['Example'])
    def test_quick_setup(self):
        def fake(url,**kw):
            self.assertIn('q=Anime%20%26%20Test&page=1',url)
            self.assertTrue(kw['json_response'])
            return {'results':[{'title':'Example','image':'https://example.com/image.jpg'}]}
        p,preview=custom.auto_setup_get('Test','https://example.com/search?q={query}&page={page}','Anime & Test',transport=fake)
        self.assertEqual(p['items'],'results')
        self.assertEqual(preview,['Example'])
    def test_empty_mapping(self):
        with self.assertRaises(ValueError): custom.detect_mapping({'data':[{'id':1,'stream':'ignore'}]})
    def test_profile(self):
        p=custom.import_profile({'kind':'metadata','provider':{'name':'Demo','url':'https://example.com/search','title':'name','token':'secret'}})
        self.assertEqual(p['token'],'')
        self.assertFalse(p['enabled'])
        with self.assertRaises(ValueError):
            custom.import_profile({'name':'Demo','url':'https://example.com','title':'name','playback_url':'not-supported'})
    def test_post_profile(self):
        p=custom.import_profile({'name':'Demo','url':'https://example.com/graphql','method':'POST','body':'{"variables":{"search":"{query}"}}','items':'data','title':'title'})
        self.assertEqual(p['method'],'POST')
        self.assertFalse(p['enabled'])
if __name__=='__main__': unittest.main()
