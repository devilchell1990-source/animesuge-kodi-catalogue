"""Episode slots and local playback validation, with no online stream resolver."""
import re
from urllib.parse import urlsplit

def count(rec):
    counts=[]
    for key in ('total','sub','dub'):
        val=str(rec.get(key,'')).strip()
        if re.fullmatch(r'[0-9][0-9,]*',val):
            counts.append(int(val.replace(',','')))
    if counts: return min(max(counts),20000)
    if str(rec.get('type','')).lower() in ('movie','film'): return 1
    return 0

def slots(rec,page=1,per_page=50):
    n=count(rec)
    page=max(1,int(page))
    start=(page-1)*per_page+1
    end=min(n,start+per_page-1)
    return [{'number':str(i),'title':'','language':''} for i in range(start,end+1)],end<n

def is_local_media(path):
    if not isinstance(path,str) or not path.strip() or any(c in path for c in ('\r','\n','\x00','|')):
        return False
    if re.match(r'^[a-zA-Z]:[\\/]',path) or path.startswith('\\\\') or path.startswith('/'):
        return True
    try: parsed=urlsplit(path)
    except ValueError: return False
    return parsed.scheme in ('file','special','smb','nfs') and bool(parsed.path or parsed.netloc)
