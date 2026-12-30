"""User-defined JSON metadata providers. Stream fields are not retained."""
from urllib.parse import quote
from html.parser import HTMLParser
import json
import re
import uuid
from .net import request, validate_url, origin
from .catalogue import clean, safe_art

FIELDS = {
    'name':'Provider name', 'url':'API URL (may contain {query} or {page})',
    'method':'Request method', 'body':'POST JSON body (optional)',
    'items':'Results array path (blank = root)', 'title':'Title field path',
    'alternate':'Alternative title field (optional)', 'description':'Synopsis field (optional)',
    'image':'Artwork URL field (optional)', 'type':'Type field (optional)',
    'total':'Episode count field (optional)', 'next':'Has-next-page field (optional)',
    'token':'Bearer token (optional)',
    'media_id':'Catalogue title ID field (optional)',
    'episode_url':'Episode metadata URL (may contain {id} or {page})',
    'episode_items':'Episode results array path (blank = root)',
    'episode_number':'Episode number field',
    'episode_title':'Episode title field (optional)',
    'episode_language':'Episode language field (optional)',
    'episode_next':'Episode has-next-page field (optional)',
}

def new_provider(name='',url=''):
    return dict(id=uuid.uuid4().hex,name=name,url=url,method='GET',body='',items='data',
                title='title',alternate='',description='',image='',type='',total='',
                next='',token='',enabled=True,media_id='',episode_url='',episode_items='data',
                episode_number='number',episode_title='title',episode_language='',episode_next='')

def anilist_preset():
    p = new_provider('AniList metadata','https://graphql.anilist.co')
    p.update(method='POST',items='data.Page.media',title='title.english|title.romaji',
             alternate='title.native',image='coverImage.large',type='format',total='episodes',
             next='data.Page.pageInfo.hasNextPage',body=json.dumps({
               'query':'query ($search: String, $page: Int) { Page(page: $page, perPage: 20) { pageInfo { hasNextPage } media(type: ANIME, search: $search, isAdult: false, sort: POPULARITY_DESC) { title { english romaji native } coverImage { large } format episodes } } }',
               'variables':{'search':'{query}','page':'{page}'}
             }))
    return p

def value(obj,path,default=None):
    if not path: return obj
    for alternative in path.split('|'):
        result=obj
        try:
            for segment in alternative.strip().split('.'):
                if isinstance(result,list):
                    result=result[int(segment)]
                elif isinstance(result,dict):
                    result=result[segment]
                else: raise KeyError(segment)
            if result is not None and result != '': return result
        except (KeyError,IndexError,ValueError,TypeError):
            continue
    return default

class PlainText(HTMLParser):
    def __init__(self): super().__init__(convert_charrefs=True); self.parts=[]
    def handle_data(self,data): self.parts.append(data)
def as_text(v):
    if v is None or isinstance(v,(list,dict)): return ''
    p=PlainText()
    p.feed(str(v))
    return clean(' '.join(p.parts))[:2500]

def render_body(v,keyword,page):
    if isinstance(v,dict): return {k:render_body(x,keyword,page) for k,x in v.items()}
    if isinstance(v,list): return [render_body(x,keyword,page) for x in v]
    if v=='{page}': return page
    if v=='{query}': return keyword or None
    if isinstance(v,str): return v.replace('{query}',keyword).replace('{page}',str(page))
    return v

def validate(p):
    if not p.get('name','').strip(): raise ValueError("Provider name is required.")
    url=p.get('url','')
    validate_url(url.replace('{query}','sample').replace('{page}','1'))
    if p['method'] not in ('GET','POST'): raise ValueError("Choose GET or POST.")
    if p['method']=='POST' and p.get('body'):
        json.loads(p['body'])
    if not p.get('title','').strip(): raise ValueError("Title mapping is required.")
    if p.get('episode_url'):
        validate_url(p['episode_url'].replace('{id}','sample').replace('{page}','1'))
        if p.get('token') and origin(p['episode_url'].replace('{id}','sample').replace('{page}','1')) != origin(url.replace('{query}','sample').replace('{page}','1')):
            raise ValueError('Bearer-token episode metadata must use the same origin as the catalogue.')
        if not p.get('episode_number','number').strip(): raise ValueError('Episode number mapping is required.')

def fetch(p,keyword='',page=1,transport=request):
    validate(p)
    page=max(1,int(page))
    url=p['url'].replace('{query}',quote(keyword,safe='')).replace('{page}',str(page))
    payload=None
    if p['method']=='POST':
        payload=render_body(json.loads(p.get('body') or '{}'),keyword,page)
    data=transport(url,method=p['method'],payload=payload,token=p.get('token',''),json_response=True)
    if isinstance(data,dict) and data.get('errors'):
        raise ValueError("The provider reported an API error. Check its request configuration.")
    rows=value(data,p.get('items',''))
    if not isinstance(rows,list):
        raise ValueError("Results mapping must point to a JSON array.")
    out=[]
    for row in rows[:200]:
        title=as_text(value(row,p['title']))
        if not title: continue
        record={'title':title}
        for key in ('alternate','description','type','total'):
            record[key]=as_text(value(row,p[key])) if p.get(key) else ''
        record['image']=safe_art(as_text(value(row,p['image']))) if p.get('image') else ''
        if p.get('media_id'):
            record['external_id']=as_text(value(row,p['media_id']))[:180]
            record['provider_id']=p['id']
        out.append(record)
    next_value=value(data,p.get('next','')) if p.get('next') else False
    more = next_value is True or (isinstance(next_value,str) and next_value.lower()=='true')
    # Don't create non-functional pagination when a provider has no page placeholder.
    return out, bool(more and '{page}' in (p['url']+p.get('body','')))

def fetch_episodes(p, external_id, page=1, transport=request):
    """Fetch episode information only; ignore all locator and player fields."""
    validate(p)
    if not p.get('episode_url'):
        raise ValueError('Configure an episode metadata URL first.')
    if '{id}' in p['episode_url'] and not external_id:
        raise ValueError('Configure a catalogue title ID mapping first.')
    page=max(1,int(page))
    url=p['episode_url'].replace('{id}',quote(str(external_id),safe='')).replace('{page}',str(page))
    data=transport(url,method='GET',token=p.get('token',''),json_response=True)
    if isinstance(data,dict) and data.get('errors'):
        raise ValueError('The episode metadata provider reported an error.')
    rows=value(data,p.get('episode_items','data'))
    if not isinstance(rows,list):
        raise ValueError('Episode results mapping must point to a JSON array.')
    out=[]
    for row in rows[:500]:
        number=as_text(value(row,p.get('episode_number','number')))[:40]
        if not number: continue
        title=as_text(value(row,p.get('episode_title','title')))[:300] if p.get('episode_title','title') else ''
        language=as_text(value(row,p['episode_language']))[:80] if p.get('episode_language') else ''
        out.append({'number':number,'title':title,'language':language})
    more=value(data,p['episode_next']) if p.get('episode_next') else False
    return out,bool((more is True or (isinstance(more,str) and more.lower()=='true')) and '{page}' in p['episode_url'])

# Automatic setup detects metadata fields only. It never maps video or player URLs.
TITLE_PATHS = [
    'title.english|title.romaji|title.native','titles.english|titles.romaji|titles.native',
    'title.en|title.romaji|title.jp','title','name','animeTitle','anime_title','englishTitle',
]
MAP_CANDIDATES = {
    'alternate':['title.native','title.romaji','titles.native','originalTitle','original_title','alternateTitle'],
    'description':['description','synopsis','summary','plot'],
    'image':['coverImage.large','coverImage.medium','images.jpg.image_url','image.url','poster.url','poster','posterUrl','poster_url','image','cover','thumbnail'],
    'type':['format','type','media_type'],
    'total':['episodes','episodeCount','episode_count','totalEpisodes','episode_total'],
    'media_id':['id','mal_id','anilistId','anime_id'],
}
NEXT_CANDIDATES=['pagination.has_next_page','pagination.hasNextPage','data.Page.pageInfo.hasNextPage','data.pagination.has_next_page','data.has_next','hasNextPage','has_next_page','more']

def _scalar(v):
    return isinstance(v,(str,int,float)) and not isinstance(v,bool) and str(v).strip()!=''

def _list_candidates(obj,path='',depth=0):
    if isinstance(obj,list):
        yield path,obj
    elif isinstance(obj,dict) and depth<5:
        for k,v in list(obj.items())[:80]:
            if isinstance(k,str) and not any(c in k for c in '.|') and isinstance(v,(dict,list)):
                yield from _list_candidates(v,(path+'.' if path else '')+k,depth+1)

def detect_mapping(data):
    """Select a likely title array and field map from a JSON metadata response."""
    best=None
    for path,rows in _list_candidates(data):
        if not rows: continue
        records=[r for r in rows[:30] if isinstance(r,dict)]
        if not records: continue
        for title in TITLE_PATHS:
            hits=sum(_scalar(value(r,title)) for r in records)
            if not hits: continue
            score=hits/len(records)*100+min(hits,10)+min(len(rows),20)*.05
            if best is None or score>best[0]:
                best=score,path,records,title
    if best is None:
        raise ValueError('No title records were detected automatically. Use manual API configuration.')
    _,path,records,title=best
    result={'items':path,'title':title}
    for field,choices in MAP_CANDIDATES.items():
        match=max(choices,key=lambda v:sum(_scalar(value(row,v)) for row in records))
        if any(_scalar(value(row,match)) for row in records):
            result[field]=match
    result['next']=''
    for option in NEXT_CANDIDATES:
        if isinstance(value(data,option),bool):
            result['next']=option
            break
    preview=[as_text(value(row,title)) for row in records[:5]]
    return result,[x for x in preview if x]

def auto_setup_get(name,url,test_query='',token='',transport=request):
    """Test a documented JSON GET metadata endpoint and propose mappings."""
    p=new_provider(name,url)
    p['token']=token
    validate(p)
    test_url=url.replace('{query}',quote(test_query,safe='')).replace('{page}','1')
    data=transport(test_url,method='GET',token=token,json_response=True)
    if isinstance(data,dict) and data.get('errors'):
        raise ValueError('API returned an error. Check its metadata endpoint.')
    mapping,preview=detect_mapping(data)
    p.update(mapping)
    validate(p)
    return p,preview

def import_profile(data):
    """Accept an explicit metadata profile, never player/stream configuration."""
    if isinstance(data,dict) and 'provider' in data:
        if data.get('kind','metadata')!='metadata':
            raise ValueError('Only metadata provider profiles are accepted.')
        data=data['provider']
    if not isinstance(data,dict):
        raise ValueError('The provider profile must be a JSON object.')
    allowed=set(FIELDS)-{'token'}
    unknown=set(data)-allowed-{'id','enabled','kind','schema_version','token'}
    if unknown:
        raise ValueError('Unknown or unsupported profile fields: '+', '.join(sorted(unknown))[:180])
    if data.get('kind','metadata')!='metadata':
        raise ValueError('Only metadata provider profiles are accepted.')
    p=new_provider()
    for field in allowed:
        if field in data:
            v=data[field]
            if not isinstance(v,str) or len(v)>20000:
                raise ValueError('Invalid profile field: '+field)
            p[field]=v
    # Credentials have to be supplied deliberately through the token editor.
    p['token']=''
    p['enabled']=False
    validate(p)
    return p
