"""Parse only public listing metadata, never episode URLs or player markup."""
from html.parser import HTMLParser
from urllib.parse import urlsplit, urljoin, urlencode
import re
from .net import request

BASE = 'https://animesuge.cz'
SECTIONS = {
    'Latest updated': '/latest-updated',
    'Recently added': '/new-release',
    'Most viewed': '/most-viewed',
    'Currently airing': '/status/currently-airing',
    'Completed': '/status/finished-airing',
}
VOID = {'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr','use'}

def clean(s):
    return ' '.join((s or '').split())

def safe_art(url):
    try:
        p = urlsplit(url)
        return url if p.scheme == 'https' and p.hostname and not p.username and not p.password else ''
    except ValueError:
        return ''

class CatalogueParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.current = None
        self.card_depth = 0
        self.entries = []
        self.genres = {}
        self.next_page = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = set(a.get('class','').split())
        if tag == 'div' and 'item' in classes and self.current is None:
            self.current = {'title':'','alternate':'','type':'','sub':'','dub':'','total':'','image':''}
            self.card_depth = len(self.stack)
        capture = None
        if tag == 'a':
            try:
                p = urlsplit(urljoin(BASE,a.get('href','')))
            except ValueError:
                p = urlsplit('')
            if p.hostname == 'animesuge.cz':
                if re.fullmatch(r'/genre/[a-z0-9-]+',p.path) and a.get('title'):
                    self.genres[clean(a['title'])] = p.path
                if 'next' in a.get('rel','').split():
                    self.next_page = True
            if self.current is not None and 'data-jp' in a and p.path.startswith('/anime/'):
                capture = 'title'
                self.current['alternate'] = clean(a['data-jp'])
        if self.current is not None:
            if tag == 'img' and not self.current['image']:
                self.current['image'] = safe_art(a.get('data-src') or a.get('src',''))
            if tag == 'span':
                for key in ('type','sub','dub','total'):
                    if key in classes:
                        capture=key
                        break
        if tag not in VOID:
            self.stack.append((tag,capture))

    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_data(self,data):
        if self.current is not None:
            for _, capture in reversed(self.stack):
                if capture:
                    self.current[capture] += data
                    break

    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0] == tag:
                if self.current is not None and i <= self.card_depth:
                    record = {k:clean(v) for k,v in self.current.items()}
                    if record['title'] and not any(x['title']==record['title'] and x['alternate']==record['alternate'] for x in self.entries):
                        self.entries.append(record)
                    self.current=None
                del self.stack[i:]
                break

def parse(html):
    parser=CatalogueParser()
    parser.feed(html)
    return parser

def listing(path,page=1,keyword=''):
    valid = path in SECTIONS.values() or path == '/filter' or re.fullmatch(r'/genre/[a-z0-9-]+',path)
    if not valid:
        raise ValueError("Unsupported public catalogue route.")
    params={'page':max(1,int(page))}
    if keyword and path=='/filter':
        params['keyword']=keyword
    return parse(request(BASE+path+'?'+urlencode(params)))
