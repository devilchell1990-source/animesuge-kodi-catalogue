"""User-defined JSON metadata providers. Stream fields are not retained."""
from urllib.parse import quote
from html.parser import HTMLParser
import json
import re
import uuid
from .net import request, validate_url
from .catalogue import clean, safe_art

FIELDS = {
    'name':'Provider name', 'url':'API URL (may contain {query} or {page})',
    'method':'Request method', 'body':'POST JSON body (optional)',
    'items':'Results array path (blank = root)', 'title':'Title field path',
    'alternate':'Alternative title field (optional)', 'description':'Synopsis field (optional)',
    'image':'Artwork URL field (optional)', 'type':'Type field (optional)',
    'total':'Episode count field (optional)', 'next':'Has-next-page field (optional)',
    'token':'Bearer token (optional)',
}

def new_provider(name='',url=''):
    return dict(id=uuid.uuid4().hex,name=name,url=url,method='GET',body='',items='data',
                title='title',alternate='',description='',image='',type='',total='',
                next='',token='',enabled=True)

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
        out.append(record)
    next_value=value(data,p.get('next','')) if p.get('next') else False
    more = next_value is True or (isinstance(next_value,str) and next_value.lower()=='true')
    # Don't create non-functional pagination when a provider has no page placeholder.
    return out, bool(more and '{page}' in (p['url']+p.get('body','')))
