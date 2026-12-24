from pathlib import Path
import re,requests,json,concurrent.futures
r=Path(__file__).resolve().parent
s=(r/'manuscrito/sample.bib').read_text()
entries=re.split(r'(?=@\w+\{)',s)[1:]
def check(e):
 key=re.search(r'@\w+\{([^,]+)',e)[1]
 m=re.search(r'doi\s*=\s*\{([^}]+)',e)
 if not m:return {'key':key,'status':'no_doi','entry':e}
 doi=m[1];url='https://api.crossref.org/works/'+doi
 if doi.startswith('10.5281'):url='https://api.datacite.org/dois/'+doi
 try:
  resp=requests.get(url,timeout=30);data=resp.json()
  (r/'bibliography'/f'{key}.json').write_text(json.dumps({'url':url,'status':resp.status_code,'data':data},indent=2))
  z=data.get('message',{}) if not doi.startswith('10.5281') else data.get('data',{}).get('attributes',{})
  return {'key':key,'doi':doi,'status':resp.status_code,'title':z.get('title',z.get('titles')),'author':z.get('author',z.get('creators')),'published':z.get('published',z.get('publicationYear')),'volume':z.get('volume'),'issue':z.get('issue'),'page':z.get('page'),'container':z.get('container-title'),'entry':e}
 except Exception as ex:return {'key':key,'error':str(ex)}
(r/'bibliography').mkdir(exist_ok=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:out=list(pool.map(check,entries))
(r/'bibliography/audit.json').write_text(json.dumps(out,indent=2))
for x in out:print(x['key'],x.get('status',x.get('error')),x.get('title'),x.get('published'),x.get('volume'),x.get('issue'),x.get('page'))
