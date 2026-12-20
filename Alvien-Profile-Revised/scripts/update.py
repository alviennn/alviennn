import os,json,urllib.request,urllib.parse,collections,html,base64
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def api(path):
    headers={'Accept':'application/vnd.github+json','User-Agent':'profile-tech-scanner'}
    if os.getenv('GH_TOKEN'): headers['Authorization']='Bearer '+os.environ['GH_TOKEN']
    with urllib.request.urlopen(urllib.request.Request('https://api.github.com'+path,headers=headers),timeout=30) as r: return json.load(r)
RULES={'React':'react','Next.js':'next','Vue':'vue','Angular':'@angular/core','Tailwind CSS':'tailwindcss','Vite':'vite','Express':'express','NestJS':'@nestjs/core','Laravel':'laravel/framework','Flutter':'sdk: flutter','Django':'django','FastAPI':'fastapi','Flask':'flask','Spring Boot':'spring-boot','Firebase':'firebase','Prisma':'prisma'}
def scan():
    owner=os.getenv('PROFILE_OWNER','alviennn'); langs=collections.Counter(); tech=collections.Counter(); page=1
    while True:
        repos=api(f'/users/{owner}/repos?per_page=100&page={page}')
        for r in repos:
            if r['fork'] or r['archived'] or r['name'].lower()==owner.lower() or r['size']==0: continue
            prefix='/repos/'+r['full_name']; languages=api(prefix+'/languages'); langs.update(languages.keys()); found=set()
            tree=api(prefix+'/git/trees/'+urllib.parse.quote(r['default_branch'],safe='')+'?recursive=1')
            if tree.get('truncated'): raise RuntimeError('Repository tree truncated: '+r['full_name'])
            for item in tree['tree']:
                p=item['path']; name=p.split('/')[-1]
                if item['type']!='blob' or name not in {'package.json','composer.json','pubspec.yaml','requirements.txt','pyproject.toml','pom.xml','build.gradle.kts','build.gradle'} or any(x in p.split('/') for x in ('node_modules','vendor','.venv','build','dist')): continue
                blob=api(prefix+'/git/blobs/'+item['sha']); content=base64.b64decode(blob['content']).decode('utf-8','replace').lower()
                if name in {'package.json','composer.json'}:
                    obj=json.loads(content); keys=set().union(*(set(obj.get(k,{})) for k in ('dependencies','devdependencies','require','require-dev'))); found.update(k for k,v in RULES.items() if v in keys)
                else:
                    import re
                    found.update(k for k,v in RULES.items() if re.search(r'(?<![\w-])'+re.escape(v)+r'(?![\w-])',content))
            tech.update(found)
        if len(repos)<100: break
        page+=1
    return {'languages':[k for k,v in langs.most_common()], 'frameworks':[k for k,v in tech.most_common()], 'status':'Synced from public repositories'}
def render(data):
    def esc(s): return html.escape(s)
    parts=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 310" role="img"><title>Repository technologies</title><rect width="640" height="310" fill="#F4F0E7"/><g font-family="Arial, sans-serif" fill="#252520">','<text x="24" y="32" font-size="12">03 / TECHNOLOGIES</text>','<text x="24" y="70" font-size="34">What I build with</text>','<path d="M24 90H350Q390 90 390 130V260H24Z" fill="#F4C541"/><path d="M398 90H616V220Q616 260 576 260H398Z" fill="#D3DEC3"/>']
    for x,key,label,width in [(38,'languages','LANGUAGES',32),(412,'frameworks','FRAMEWORKS',21)]:
        parts.append(f'<text x="{x}" y="116" font-size="12">{label}</text>'); lines=[]; line=''
        for name in data[key]:
            candidate=(line+', ' if line else '')+name
            if len(candidate)>width and line: lines.append(line); line=name
            else: line=candidate
        if line: lines.append(line)
        if not lines: lines=['Awaiting scan' if data['status']=='Awaiting first scan' else 'None detected']
        if len(lines)>5: lines=lines[:4]+['More in technologies.json']
        for i,line in enumerate(lines): parts.append(f'<text x="{x}" y="{143+i*23}" font-size="15">{esc(line)}</text>')
    parts.append(f'<text x="24" y="290" font-size="12">{esc(data["status"])}</text></g></svg>'); return ''.join(parts)
if __name__=='__main__':
    import sys
    data={'languages':[],'frameworks':[],'status':'Awaiting first scan'} if '--preview' in sys.argv else scan()
    (ROOT/'data/technologies.json').write_text(json.dumps(data,indent=2)+'\n'); (ROOT/'assets/technologies.svg').write_text(render(data))
