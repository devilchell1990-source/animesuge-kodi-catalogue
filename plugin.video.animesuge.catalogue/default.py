"""Native Kodi catalogue UI and local provider manager."""
import hashlib
import json
import os
import sys
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs
from resources.lib import catalogue, custom, episodes

ADDON = xbmcaddon.Addon()
BASE = sys.argv[0]
HANDLE = int(sys.argv[1])
PARAM = {k:v[0] for k,v in parse_qs(sys.argv[2].lstrip('?'),keep_blank_values=True).items()}
PROFILE = Path(xbmcvfs.translatePath(ADDON.getAddonInfo('profile')))
PROFILE.mkdir(parents=True, exist_ok=True)
DIALOG = xbmcgui.Dialog()
NAME = 'AnimeSuge Catalogue'

def read_json(name, default):
    try:
        return json.loads((PROFILE/name).read_text(encoding='utf-8'))
    except (OSError, ValueError): return default

def save_json(name, data):
    path=PROFILE/name
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    try: os.chmod(tmp,0o600)
    except OSError: pass
    os.replace(tmp,path)

def providers():
    p=read_json('providers.json',[])
    return p if isinstance(p,list) else []

def provider(pid):
    for p in providers():
        if p.get('id')==pid: return p
    raise ValueError('This provider no longer exists.')

def update_provider(p):
    rows=[x for x in providers() if x.get('id')!=p['id']]
    rows.append(p)
    save_json('providers.json',rows)

def text(v):
    # Prevent remote strings from introducing Kodi markup.
    return str(v or '').replace('[','(').replace(']',')')

def route(action, **kwargs):
    return BASE+'?'+urlencode(dict(action=action,**kwargs))

def add(label,action,*,record=None,**kwargs):
    li=xbmcgui.ListItem(label=text(label))
    if record:
        li.setInfo('video',{'title':text(record['title']),'plot':text(record.get('description')),
                            'originaltitle':text(record.get('alternate'))})
        if record.get('image'): li.setArt({'thumb':record['image'],'poster':record['image']})
    xbmcplugin.addDirectoryItem(HANDLE,route(action,**kwargs),li,isFolder=True)

def end(success=True):
    xbmcplugin.endOfDirectory(HANDLE,succeeded=success,cacheToDisc=False)

def root():
    for label,path in catalogue.SECTIONS.items(): add(label,'catalog',path=path)
    add('Genres','genres')
    add('Search AnimeSuge','search')
    add('My watchlist','watchlist')
    add('My custom APIs','sources')
    add('API Manager','manage')
    add('About this release','about')
    end()

def watch_key(rec):
    return hashlib.sha256((rec.get('title','').casefold()+'|'+rec.get('alternate','').casefold()).encode()).hexdigest()[:24]

def watch():
    p=read_json('watchlist.json',{})
    return p if isinstance(p,dict) else {}

def add_record(rec):
    record=dict(rec)
    # Keep only metadata; no external page, episode, video or stream locator.
    allowed=('title','alternate','description','image','type','sub','dub','total','provider_id','external_id')
    record={k:str(record.get(k,'') or '')[:2500] for k in allowed}
    title=record['title']
    if record.get('type'): title+=' · '+record['type']
    add(title,'details',record=record,data=json.dumps(record,ensure_ascii=False))

def details(rec):
    add(rec['title'],'information',data=json.dumps(rec,ensure_ascii=False),record=rec)
    info=[]
    if rec.get('alternate'): info.append(rec['alternate'])
    if rec.get('type'): info.append('Type: '+rec['type'])
    for key,label in [('sub','Subtitled episodes listed'),('dub','Dubbed episodes listed'),('total','Total episodes')]:
        if rec.get(key): info.append(label+': '+rec[key])
    if info: add('Details — '+' · '.join(info),'information',data=json.dumps(rec,ensure_ascii=False))
    exists=watch_key(rec) in watch()
    add('Remove from watchlist' if exists else 'Add to watchlist','watch_toggle',data=json.dumps(rec,ensure_ascii=False))
    add('Episodes','episodes',data=json.dumps(rec,ensure_ascii=False))
    add('Select an episode manually','manual_episode',data=json.dumps(rec,ensure_ascii=False))
    end()

def details_text(rec):
    lines=[rec['title']]
    labels={'alternate':'Alternative title','type':'Type','sub':'Sub episodes','dub':'Dub episodes','total':'Episode count'}
    for k,label in labels.items():
        if rec.get(k): lines.append(label+': '+rec[k])
    if rec.get('description'): lines+=['',rec['description']]
    DIALOG.textviewer(NAME,'\n'.join(lines))
    details(rec)


def episode_data(rec,number,title='',language=''):
    return dict(data=json.dumps(rec,ensure_ascii=False),number=number,episode_title=title,language=language)

def episode_label(number,title='',language=''):
    return 'Episode '+str(number)+(' — '+title if title else '')+(' · '+language if language else '')

def episode_list(rec,page=1):
    p=None
    if rec.get('provider_id'):
        p=next((x for x in providers() if x.get('id')==rec['provider_id'] and x.get('enabled')),None)
    if p and p.get('episode_url'):
        rows,more=custom.fetch_episodes(p,rec.get('external_id',''),page)
    else:
        rows,more=episodes.slots(rec,page)
    xbmcplugin.setContent(HANDLE,'episodes')
    for row in rows:
        add(episode_label(row['number'],row['title'],row['language']),'episode',**episode_data(rec,row['number'],row['title'],row['language']))
    if more:
        add('Next page ›','episodes',data=json.dumps(rec,ensure_ascii=False),page=page+1)
    if not rows:
        add('Select episode manually','manual_episode',data=json.dumps(rec,ensure_ascii=False))
        DIALOG.ok(NAME,'No episode metadata is available. You can select an episode manually or configure an episode metadata endpoint.')
    end()

def local_links():
    rows=read_json('local_media.json',{})
    return rows if isinstance(rows,dict) else {}

def episode_key(rec,number):
    return watch_key(rec)+':'+str(number)

def episode_menu(rec,number,title='',language=''):
    args=episode_data(rec,number,title,language)
    entries=local_links().get(episode_key(rec,number),[])
    for item in entries:
        label='Play local file · '+item.get('edition','Other')+' · '+item.get('quality','Unspecified')
        li=xbmcgui.ListItem(label=text(label))
        li.setProperty('IsPlayable','true')
        li.setInfo('video',{'title':text(rec['title']+' — '+episode_label(number,title,language)),'mediatype':'episode'})
        xbmcplugin.addDirectoryItem(HANDLE,route('play_local',**args,link_id=item['id']),li,isFolder=False)
    add('Link a local video file','attach_local',**args)
    if entries: add('Remove a local file link','remove_local',**args)
    add('Online playback status','playback_info',**args)
    end()

def attach_local(rec,number,title='',language=''):
    path=DIALOG.browseSingle(1,'Select a video file you are authorised to play','video','.mkv|.mp4|.avi|.mov|.webm|.m4v|.ts|.mpg|.mpeg|.wmv')
    if not path:
        episode_menu(rec,number,title,language); return
    if not episodes.is_local_media(path) or not xbmcvfs.exists(path):
        DIALOG.ok(NAME,'Choose an existing local file or a file from your connected local network library. HTTP streams are not supported here.')
        episode_menu(rec,number,title,language); return
    editions=['Original / subtitled','Dubbed','Other / dual audio']
    selected=DIALOG.select('Label this file version',editions)
    if selected<0: episode_menu(rec,number,title,language); return
    qualities=['Unspecified','480p','720p','1080p','1440p','2160p']
    quality=DIALOG.select('Label the file quality (optional; not detected)',qualities)
    if quality<0: episode_menu(rec,number,title,language); return
    rows=local_links(); key=episode_key(rec,number)
    entries=rows.setdefault(key,[])
    if not any(x.get('path')==path and x.get('edition')==editions[selected] and x.get('quality')==qualities[quality] for x in entries):
        entries.append({'id':uuid.uuid4().hex,'path':path,'edition':editions[selected],'quality':qualities[quality]})
    save_json('local_media.json',rows)
    episode_menu(rec,number,title,language)

def remove_local(rec,number,title='',language=''):
    rows=local_links(); key=episode_key(rec,number); entries=rows.get(key,[])
    if entries:
        i=DIALOG.select('Remove a link (does not delete the media file)',[x['edition']+' · '+x['quality'] for x in entries])
        if i>=0 and DIALOG.yesno(NAME,'Remove this association? The file will not be deleted.'):
            del entries[i]; save_json('local_media.json',rows)
    episode_menu(rec,number,title,language)

def play_local(rec,number,link_id):
    entries=local_links().get(episode_key(rec,number),[])
    entry=next((x for x in entries if x.get('id')==link_id),None)
    path=entry.get('path','') if entry else ''
    if not episodes.is_local_media(path) or not xbmcvfs.exists(path):
        DIALOG.ok(NAME,'The linked local file is unavailable. Link it again from the episode menu.')
        xbmcplugin.setResolvedUrl(HANDLE,False,xbmcgui.ListItem())
        return
    li=xbmcgui.ListItem(path=path)
    li.setInfo('video',{'title':text(rec['title']+' — Episode '+number),'mediatype':'episode'})
    xbmcplugin.setResolvedUrl(HANDLE,True,li)

def load_catalog(path,page=1,keyword=''):
    result=catalogue.listing(path,page,keyword)
    xbmcplugin.setContent(HANDLE,'tvshows')
    for rec in result.entries: add_record(rec)
    if result.next_page:
        add('Next page ›','catalog',path=path,page=page+1,keyword=keyword)
    if not result.entries:
        DIALOG.ok(NAME,'No catalogue items were returned. The site may have changed its public listing HTML or may be temporarily unavailable.')
    end()

def genres():
    result=catalogue.listing('/latest-updated')
    for label,path in sorted(result.genres.items(),key=lambda x:x[0].casefold()):
        add(label,'catalog',path=path)
    if not result.genres: DIALOG.ok(NAME,'No genres were found in the listing navigation.')
    end()

def manage():
    add('Quick setup — detect JSON metadata automatically','quick_setup')
    add('Add AniList metadata preset (test & save)','add_anilist')
    add('Anime Bench local metadata preset','add_bench_metadata')
    add('Import metadata provider JSON','import_profile')
    add('Advanced manual API configuration','add_provider')
    add('API configuration help','help')
    for p in providers():
        add(('Enabled' if p.get('enabled') else 'Disabled')+' · '+p['name'],'edit_provider',pid=p['id'])
    end()

def sources():
    enabled=[p for p in providers() if p.get('enabled')]
    for p in enabled: add(p['name'],'source_menu',pid=p['id'])
    if not enabled: add('Add a custom API in API Manager','manage')
    end()

def source_menu(p):
    if not p.get('enabled'):
        DIALOG.ok(NAME,'Enable this provider in API Manager first.')
        sources(); return
    add('Browse '+p['name'],'custom_list',pid=p['id'])
    if '{query}' in (p['url']+p.get('body','')):
        add('Search '+p['name'],'custom_search',pid=p['id'])
    end()

def custom_list(p,keyword='',page=1):
    if not p.get('enabled'): raise ValueError('Provider is disabled.')
    rows,more=custom.fetch(p,keyword,page)
    xbmcplugin.setContent(HANDLE,'tvshows')
    for rec in rows: add_record(rec)
    if more: add('Next page ›','custom_list',pid=p['id'],keyword=keyword,page=page+1)
    if not rows: DIALOG.ok(NAME,'Provider connected, but no mapped title records were returned. Check the search or the field mappings.')
    end()

def ask(prompt,default='',secret=False):
    kwargs={'defaultt':str(default)}
    if secret: kwargs['option']=getattr(xbmcgui,'ALPHANUM_HIDE_INPUT',0)
    return DIALOG.input(prompt,**kwargs)

def add_provider():
    name=ask('API provider name')
    if not name: manage(); return
    url=ask('HTTPS endpoint URL')
    if not url: manage(); return
    p=custom.new_provider(name,url)
    method=DIALOG.select('Request method',['GET','POST JSON'])
    if method<0: manage(); return
    p['method']='POST' if method==1 else 'GET'
    if p['method']=='POST': p['body']=ask('POST JSON body (may use query/page placeholders)','{}')
    p['items']=ask('Path to JSON results array (blank = root)','data')
    p['title']=ask('Title field path','title') or 'title'
    try:
        custom.validate(p)
    except Exception as e:
        DIALOG.ok(NAME,'Configuration not saved: '+str(e))
        manage(); return
    update_provider(p)
    edit_provider(p)


def quick_setup(preset=False):
    name='Anime Bench metadata' if preset else ask('Metadata provider name')
    if not name: manage(); return
    url='http://localhost:8787/api/search?q={query}' if preset else ask('Documented JSON metadata API URL')
    if not url: manage(); return
    term=ask('Test search phrase (optional)','Naruto') if '{query}' in url else ''
    token=''
    if not preset and DIALOG.yesno(NAME,'Does this metadata API require a bearer token?'):
        token=ask('Bearer token',secret=True)
    try:
        p,titles=custom.auto_setup_get(name,url,term,token)
        sample='\n'.join(titles[:5])
        msg='Metadata detected successfully.\nArray: '+(p['items'] or '(root)')+'\nTitle: '+p['title']+'\n\nSample titles:\n'+sample
        if DIALOG.yesno('Save detected provider?',msg):
            update_provider(p)
            source_menu(p)
        else: manage()
    except Exception as e:
        DIALOG.ok(NAME,error_message(e)+'\nUse a running, documented JSON metadata API or configure the provider manually.')
        manage()

def add_anilist_tested():
    p=custom.anilist_preset()
    try:
        rows,_=custom.fetch(p,'Naruto',1)
        if not rows: raise ValueError('No title records were returned by the metadata preset.')
        if DIALOG.yesno('Save AniList preset?','Connection succeeded. Example: '+rows[0]['title']):
            update_provider(p); source_menu(p)
        else: manage()
    except Exception as e:
        if DIALOG.yesno(NAME,error_message(e)+'\nSave this metadata preset disabled until you can test it?'):
            p['enabled']=False; update_provider(p); edit_provider(p)
        else: manage()

def import_provider_file():
    path=DIALOG.browseSingle(1,'Select a metadata provider JSON profile','files','.json')
    if not path: manage(); return
    if not episodes.is_local_media(path):
        DIALOG.ok(NAME,'Choose a local or connected library JSON file.'); manage(); return
    handle=None
    try:
        handle=xbmcvfs.File(path)
        if handle.size()>256*1024: raise ValueError('Provider profile is too large (maximum 256 KB).')
        data=json.loads(handle.read(256*1024+1))
        p=custom.import_profile(data)
        summary='Provider: '+p['name']+'\nMethod: '+p['method']+'\nTitle mapping: '+p['title']+'\n\nImport this metadata provider? Credentials will not be imported.'
        if DIALOG.yesno('Import metadata provider',summary):
            update_provider(p)
            DIALOG.ok(NAME,'Imported disabled. Test the connection, set credentials if needed, then enable the provider.')
            edit_provider(p)
        else: manage()
    except Exception as e:
        DIALOG.ok(NAME,error_message(e)); manage()
    finally:
        if handle is not None: handle.close()

def edit_provider(p):
    add('Test connection','test_provider',pid=p['id'])
    add('Disable provider' if p.get('enabled') else 'Enable provider','toggle_provider',pid=p['id'])
    for key,label in custom.FIELDS.items():
        v=p.get(key,'')
        if key=='token': v='Configured' if v else 'Not set'
        if key=='body': v='Configured' if v else 'Not set'
        add(label+(' — '+str(v)[:100] if v else ' — Not set'),'edit_field',pid=p['id'],field=key)
    add('Delete provider','delete_provider',pid=p['id'])
    end()

def edit_field(p,key):
    if key not in custom.FIELDS: raise ValueError('Unknown configuration field.')
    if key=='method':
        i=DIALOG.select('Request method',['GET','POST JSON'],preselect=1 if p['method']=='POST' else 0)
        if i<0: edit_provider(p); return
        v='POST' if i==1 else 'GET'
    elif key=='token':
        choice=DIALOG.select('Bearer token',['Set / replace token','Clear token'])
        if choice<0: edit_provider(p); return
        v='' if choice==1 else ask('Enter bearer token',secret=True)
        if choice==0 and not v: edit_provider(p); return
    else:
        v=ask(custom.FIELDS[key],p.get(key,''))
        if v=='' and not DIALOG.yesno(NAME,'Save this field as empty?'):
            edit_provider(p); return
    candidate=dict(p,**{key:v})
    try: custom.validate(candidate)
    except Exception as e:
        DIALOG.ok(NAME,'Not saved: '+str(e)); edit_provider(p); return
    update_provider(candidate); edit_provider(candidate)

def test_provider(p):
    keyword=''
    if '{query}' in p.get('url','')+p.get('body',''):
        keyword=ask('Optional test search term','Cowboy Bebop')
    try:
        rows,more=custom.fetch(p,keyword,1)
        message='API responded successfully. Mapped %d titles.'%len(rows)
        if rows: message+='\nExample: '+rows[0]['title']
        else: message+='\nCheck the title and results mapping if you expected records.'
        DIALOG.ok(NAME,message)
    except Exception as e:
        DIALOG.ok(NAME,error_message(e))
    edit_provider(p)

def error_message(e):
    if isinstance(e,HTTPError): return 'HTTP %d. Check the endpoint and authorisation in API Manager.'%e.code
    if isinstance(e,URLError): return 'Network request failed. Check your connection and the provider URL.'
    if isinstance(e,json.JSONDecodeError): return 'Expected valid JSON. Check the endpoint or POST JSON body.'
    if isinstance(e,ValueError): return str(e)
    return 'Unexpected error. See Kodi log for the error category.'

HELP="""Use Quick setup to detect fields from a documented JSON GET metadata endpoint. Import a provider JSON profile using the local file chooser, or configure one manually. Choose GET or POST JSON for advanced setup. A URL may contain {query} and {page}; they are substituted safely. POST JSON may put these exact placeholders in string values. Map the results array with a dotted path (for example data.Page.media). Map title and optional metadata fields with dotted paths. Use title.english|title.romaji for fallback. Leave results path blank for a root array. A has-next-page mapping may point to a boolean. For separate episode metadata, map the catalogue title ID and set an Episode metadata URL containing {id} and optionally {page}, an episode array path, number and title fields, language and next-page mapping. This retrieves episode metadata only. Tokens are saved on this Kodi profile, so do not share its add-on data folder. Configure only APIs you are authorised to access."""
def main():
    action=PARAM.get('action','root')
    page=max(1,int(PARAM.get('page','1')))
    pid=PARAM.get('pid','')
    if action=='root': root()
    elif action=='catalog': load_catalog(PARAM.get('path',''),page,PARAM.get('keyword',''))
    elif action=='search':
        q=ask('Search the AnimeSuge catalogue')
        if q: load_catalog('/filter',1,q)
        else: root()
    elif action=='genres': genres()
    elif action=='manage': manage()
    elif action=='sources': sources()
    elif action=='add_provider': add_provider()
    elif action=='add_anilist': add_anilist_tested()
    elif action=='quick_setup': quick_setup()
    elif action=='add_bench_metadata': quick_setup(True)
    elif action=='import_profile': import_provider_file()
    elif action=='edit_provider': edit_provider(provider(pid))
    elif action=='edit_field': edit_field(provider(pid),PARAM.get('field',''))
    elif action=='test_provider': test_provider(provider(pid))
    elif action=='toggle_provider':
        p=provider(pid); p['enabled']=not p.get('enabled'); update_provider(p); edit_provider(p)
    elif action=='delete_provider':
        p=provider(pid)
        if DIALOG.yesno(NAME,'Delete '+p['name']+'?'):
            save_json('providers.json',[x for x in providers() if x.get('id')!=pid])
        manage()
    elif action=='source_menu': source_menu(provider(pid))
    elif action=='custom_list': custom_list(provider(pid),PARAM.get('keyword',''),page)
    elif action=='custom_search':
        p=provider(pid); q=ask('Search '+p['name'])
        if q: custom_list(p,q,1)
        else: source_menu(p)
    elif action=='watchlist':
        rows=watch()
        for rec in rows.values(): add_record(rec)
        if not rows: DIALOG.ok(NAME,'Your watchlist is empty. Open a title and add it to the watchlist.')
        end()
    elif action in ('details','information','watch_toggle'):
        rec=json.loads(PARAM.get('data','{}'))
        if not rec.get('title'): raise ValueError('Title data unavailable.')
        if action=='details': details(rec)
        elif action=='information': details_text(rec)
        else:
            rows=watch(); k=watch_key(rec)
            if k in rows: del rows[k]
            else: rows[k]=rec
            save_json('watchlist.json',rows); details(rec)
    elif action in ('episodes','manual_episode','episode','attach_local','remove_local','play_local'):
        rec=json.loads(PARAM.get('data','{}'))
        if not rec.get('title'): raise ValueError('Title data unavailable.')
        number=PARAM.get('number','')
        title=PARAM.get('episode_title','')
        language=PARAM.get('language','')
        if action=='episodes': episode_list(rec,page)
        elif action=='manual_episode':
            n=ask('Enter episode number','1')
            if n and len(n)<=40: episode_menu(rec,n)
            else: details(rec)
        elif not number: raise ValueError('Episode number unavailable.')
        elif action=='episode': episode_menu(rec,number,title,language)
        elif action=='attach_local': attach_local(rec,number,title,language)
        elif action=='remove_local': remove_local(rec,number,title,language)
        elif action=='play_local': play_local(rec,number,PARAM.get('link_id',''))
    elif action=='playback_info':
        DIALOG.ok(NAME,'Local media playback is supported. Online video stream extraction and playback are not configured. Configure an authorised playback interface in a future release.')
        end(False)
    elif action=='help':
        DIALOG.textviewer('API configuration help',HELP); manage()
    elif action=='about':
        DIALOG.textviewer(NAME,'Version 0.2.0\nIndependent catalogue browser, not affiliated with AnimeSuge.\nIncludes catalogue browsing, episode metadata, watchlist, custom APIs, and user-linked local video playback.\nNo online stream extraction or playback in this release.')
        root()
    else: raise ValueError('Unknown action.')

try: main()
except Exception as exc:
    xbmc.log(NAME+': '+type(exc).__name__,xbmc.LOGERROR)
    DIALOG.ok(NAME,error_message(exc))
    if PARAM.get('action')=='play_local': xbmcplugin.setResolvedUrl(HANDLE,False,xbmcgui.ListItem())
    else: end(False)
