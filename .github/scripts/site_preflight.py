#!/usr/bin/env python3
"""Fail-closed release acceptance for the MathewUrsua.com static website.
Run BEFORE any GitHub tree / branch / Pages deployment operation.
"""
from pathlib import Path
import re,json,sys,hashlib,xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
ROOT=Path(__file__).resolve().parents[2]
errors=[];checks=[]
def check(name,condition,details=''):
 checks.append((name,bool(condition),details))
 if not condition:errors.append(f'{name}: {details}')
 return bool(condition)
canonicals={'index.html':'https://mathewursua.com/','portfolio.html':'https://mathewursua.com/portfolio.html'}
parsed={}
for page,url in canonicals.items():
 src=(ROOT/page).read_text()
 soup=BeautifulSoup(src,'html.parser');parsed[page]=soup
 c=soup.find_all('link',rel=lambda x:x and 'canonical' in x)
 check(page+' canonical exactly once',len(c)==1 and c[0].get('href')==url, str([x.get('href') for x in c]))
 og=soup.find('meta',attrs={'property':'og:url'})
 check(page+' OG URL',og and og.get('content')==url,og.get('content') if og else 'missing')
 robots=soup.find('meta',attrs={'name':'robots'})
 check(page+' is not noindexed',robots is None or 'noindex' not in robots.get('content','').lower())
 scripts=soup.select('script[type="application/ld+json"]')
 try:
  schema=[json.loads(s.string or s.get_text()) for s in scripts]
  check(page+' JSON-LD parse and context',len(schema)==1 and schema[0]['@context']=='https://schema.org')
  if page=='index.html':
   g=schema[0]['@graph'];person=next(x for x in g if x.get('@type')=='Person');profile=next(x for x in g if x.get('@type')=='ProfilePage')
   check('home Person ID',person['@id']=='https://mathewursua.com/#person' and person['name']=='Mathew Ursua')
   check('home Person sameAs',person.get('sameAs')==['https://mathewursua.substack.com/','https://about.me/themathewursua','https://meantforbrains.wordpress.com/','https://about.me/mathewursua','https://meantforbrains.wordpress.com/about/'])
   check('ProfilePage mainEntity',profile.get('mainEntity')=={'@id':person['@id']})
  else:
   check('portfolio is a collection page about same person',schema[0].get('@type')=='CollectionPage' and schema[0].get('about',{}).get('@id')=='https://mathewursua.com/#person')
 except Exception as e:check(page+' JSON-LD parse',False,str(e))
 check(page+' one H1',len(soup.find_all('h1'))==1)
 check(page+' no duplicate HTML ids',len([x.get('id') for x in soup.select('[id]')])==len(set(x.get('id') for x in soup.select('[id]'))))
 check(page+' real favicon',soup.find('link',href='/favicon.ico') is not None)
 check(page+' signature quotation exact',len(soup.select('.mu-signature-lockup .mu-signature-quote'))==1 and soup.select_one('.mu-signature-quote').get_text(strip=True)=='“Infant footsteps to a window on a day that brings rain. I know.”')
 check(page+' all photos have text alternative',not [x for x in soup.find_all('img') if x.get('alt') is None])
 check(page+' signature image exists',soup.select_one('.mu-signature-lockup img').get('src')=='assets/signature-header.png')
 ids={x.get('id') for x in soup.select('[id]')}
 for x in soup.select('[href]'):
  href=x.get('href')
  if href.startswith('http:') or href.startswith('https:') or href.startswith('mailto:'):continue
  if href.startswith('#'):check(page+' fragment '+href,href[1:] in ids)
  elif href.startswith('/#'):check(page+' shared root fragment '+href,href[2:] in {y.get('id') for y in BeautifulSoup((ROOT/'index.html').read_text(),'html.parser').select('[id]')})
  elif href.startswith('/'):
   if href=='/':continue
   if '#' in href:href=href.split('#')[0]
   check(page+' local absolute path '+href,(ROOT/href.lstrip('/')).is_file() or (href.endswith('/') and (ROOT/href.lstrip('/')/'index.html').is_file()))
  else:
   clean=href.split('#')[0].split('?')[0]
   if clean:check(page+' local linked file '+clean,(ROOT/clean).is_file(),clean)
 for img in soup.find_all('img'):
  src=img.get('src','')
  if src and not src.startswith('http'):check(page+' image asset '+src,(ROOT/src.lstrip('/')).is_file())
 # Absence of editorial placeholders and internal QA language on public page
 check(page+' no placeholder/review-package prose',not any(x in src.lower() for x in ['playback availability not independently confirmed','two untouched source composites','six panels extracted','review package','mu-book-cover-art']))
# Both headers identical except per-page aria-current on navigation.
a=parsed['index.html'].select_one('header .mast');b=parsed['portfolio.html'].select_one('header .mast')
for mast in [a,b]:
 for el in mast.select('[aria-current]'):el.attrs.pop('aria-current',None)
check('header and navigation markup parity',a.decode()==b.decode(),(a.decode()[:200],b.decode()[:200]))
check('home nav active correct',BeautifulSoup((ROOT/'index.html').read_text(),'html.parser').select_one('nav[aria-label="Main navigation"] a[aria-current="page"]') is not None)
check('book mock removed',not parsed['index.html'].select('.mu-book-cover-art'))
cover=ROOT/'assets/books/comeback-of-the-century-published-cover.jpg'
check('authentic cover is present',cover.is_file())
if cover.is_file():
 from PIL import Image
 with Image.open(cover) as im:
  check('cover dimensions',im.size==(943,1500),str(im.size))
 reference=Path('/mnt/data/71ee5LTgRqL._SL1500_.jpg')
 if reference.exists():check('cover bytes identical to author JPG',hashlib.sha256(reference.read_bytes()).hexdigest()==hashlib.sha256(cover.read_bytes()).hexdigest())
check('cover links to exact user Amazon link',parsed['index.html'].select_one('a.mu-book-cover-link').get('href')=='https://a.co/d/0e0VC77t')
check('original publications panel removed', 'Writing, video and fieldwork' not in (ROOT/'index.html').read_text() and not parsed['index.html'].select('.mu-publications'))
for pg in canonicals:
 nav=parsed[pg].select_one('nav.mu-social-links#selected-writing')
 check(pg+' footer social nav exists',nav is not None)
 if nav:
  links=nav.find_all('a')
  check(pg+' footer contains three distinct labelled links',len(links)==3 and len({a.get('href') for a in links})==3 and all(a.get_text(' ',strip=True) for a in links))
  check(pg+' supports platform/account labels',all(a.select_one('.mu-social-platform') and a.select_one('.mu-social-label') for a in links))
  check(pg+' icon assets present',all((ROOT/i['src']).is_file() for i in nav.find_all('img')))
check('footer links match on both pages',str(parsed['index.html'].select_one('nav.mu-social-links'))==str(parsed['portfolio.html'].select_one('nav.mu-social-links')))
check('old publication card CTA removed', 'Writing on Substack ↗' not in (ROOT/'index.html').read_text())
check('book CTA retained',any(a.get('href')=='https://a.co/d/0e0VC77t' for a in parsed['index.html'].select('a.mu-book-buy')))
check('Honolulu video retained',parsed['index.html'].select_one('iframe[src^="https://www.youtube-nocookie.com/embed/j6mDC0QaW_s?"]') is not None)
check('Mileka article link retained',any(a.get('href')=='https://mathewursua.substack.com/p/why-independent-photographers-must' for a in parsed['index.html'].select('a[href]')))
check('no GA fake measurement ID',not any(re.search(r'G-[A-Z0-9]{6,}',(ROOT/page).read_text()) for page in canonicals))
check('Option C steel gray CSS rules included','Lillian Option C' in (ROOT/'assets/site.css').read_text() and '#68757B' in (ROOT/'assets/site.css').read_text())
# Sitemaps must mention only available canonical pages
ns={'s':'http://www.sitemaps.org/schemas/sitemap/0.9'}
try:
 urls=[n.text for n in ET.parse(ROOT/'sitemap.xml').findall('.//s:loc',ns)]
 public_letter_url="https://mathewursua.com/assets/public/letters/2026-11-17-shane-grace-photo-editor-open-letter.pdf"
 public_letter_path=ROOT/"assets/public/letters/2026-11-17-shane-grace-photo-editor-open-letter.pdf"
 check('sitemap canonical pages plus approved public PDF',urls==list(canonicals.values())+['https://mathewursua.com/new-frontiers-in-social-justice.html',public_letter_url,'https://mathewursua.com/donate.html','https://mathewursua.com/zelle.html','https://mathewursua.com/grandfathers-car.html','https://mathewursua.com/athenian-tragedy/'],str(urls))
 check('public Grace letter exists and matches verified SHA-256',public_letter_path.is_file() and hashlib.sha256(public_letter_path.read_bytes()).hexdigest()=="40f354c6aa4bc1216dc57933491ba3abe89f914a227747732007c0354acd185e",str(public_letter_path))
except Exception as e:check('sitemap XML parsed',False,str(e))
check('robots sitemap discovery', 'Sitemap: https://mathewursua.com/sitemap.xml' in (ROOT/'robots.txt').read_text())
for path,target in [('assets/index.html','https://mathewursua.com/'),('assets/portfolio.html','https://mathewursua.com/portfolio.html')]:
 s=BeautifulSoup((ROOT/path).read_text(),'html.parser')
 check(path+' legacy noindex',s.find('meta',attrs={'name':'robots'}).get('content')=='noindex,follow')
 check(path+' legacy canonical',s.find('link',attrs={'rel':'canonical'}).get('href')==target)

# RC4 regression: both-page JavaScript, common ribbon, and latest hotfix retained.
for page in canonicals:
 s=parsed[page]
 check(page+' shared JS loads normally',len(s.select('script[src="assets/site.js"][defer]'))==1)
 check(page+' exactly one JSON-LD script',len(s.select('script[type="application/ld+json"]'))==1)
 check(page+' no corrupt script tag', '<script ty<script' not in (ROOT/page).read_text() and '</script>fer=""' not in (ROOT/page).read_text())
 check(page+' no index-only a782 patch',not s.select('#mu-20261031-index-only-adjustments') and not s.select('#mu-20261031-image-fallbacks'))
 check(page+' shared header has authored signature',s.select_one('header .mu-signature-quote') is not None)
css_current=(ROOT/'assets/site.css').read_text()
js_current=(ROOT/'assets/site.js').read_text()
check('ribbon patch exists as common CSS','v1.7.2 RC4' in css_current and 'position: sticky !important' in css_current)
check('charcoal motto retained',parsed['index.html'].select_one('.mu-hero-strap').get_text(' ',strip=True)=='WITNESS. INVESTIGATE. CHALLENGE.' and '#25292b !important' in css_current)
check('shared fallback has hero and signature',all(x in js_current for x in ['.mu-hero-art img','.brand--signature img','raw.githubusercontent.com','mu-art-unavailable','mu-signature-text-fallback']))
check('preflight covers both pages',len(parsed)==2)


# Additional v1.8.0 acceptance checks, retaining all original page invariants.
nf_source=(ROOT/'new-frontiers-in-social-justice.html').read_text()
nf=BeautifulSoup(nf_source,'html.parser')
nc=nf.find('link',rel='canonical')
check('frontiers canonical',nc is not None and nc.get('href')=='https://mathewursua.com/new-frontiers-in-social-justice.html')
check('frontiers editorial hero',nf.select_one('h1#nf-hero-heading') is not None and nf.select_one('main#main') is not None)
check('frontiers sections',[e.get('id') for e in nf.select('.nf-chapter-kicker')]==['frontier-i','frontier-ii','frontier-iii','frontier-iv','frontier-v','frontier-vi'])
check('frontiers full copy',len(nf.select_one('main#main').get_text(' ',strip=True).split())>6500)
check('frontiers seven conceptual images',len(nf.select('.nf-hero-art img'))==1 and len(nf.select('.nf-chapter-art img'))==6)
check('frontiers six navigation anchors',[a.get('href') for a in nf.select('.nf-internal-nav a')]==['#frontier-i','#frontier-ii','#frontier-iii','#frontier-iv','#frontier-v','#frontier-vi'])
v_art=nf.select_one('.nf-chapter-art img[src="assets/illustrations/nf-expression-red-v01.webp"]')
check('Frontier V approved illustration',v_art is not None and v_art.get('width')=='2172' and v_art.get('height')=='724' and (ROOT/'assets/illustrations/nf-expression-red-v01.webp').is_file())
# Frontier VI approved conceptual illustration must appear directly below its heading.
vi_heading=nf.select_one('#frontier-vi')
vi_title=vi_heading.find_next_sibling('h2') if vi_heading else None
vi_figure=vi_title.find_next_sibling() if vi_title else None
vi_art=vi_figure.select_one('img') if vi_figure and 'nf-chapter-art' in vi_figure.get('class',[]) else None
vi_path=ROOT/'assets/illustrations/nf-self-authorship-red-v01.webp'
check('Frontier VI approved illustration',vi_art is not None and vi_art.get('src')=='assets/illustrations/nf-self-authorship-red-v01.webp' and vi_art.get('width')=='2172' and vi_art.get('height')=='724' and bool(vi_art.get('alt')) and vi_figure.find('figcaption') is not None and vi_path.is_file())
if vi_path.is_file():
 raw=vi_path.read_bytes()
 check('Frontier VI illustration hash',hashlib.sha1(b'blob '+str(len(raw)).encode()+bytes([0])+raw).hexdigest()=='f70e76ed0a2b20a4ccdc72ec20f550852e511bfb')
# Frontier VI documentary assets are distinct from the earlier conceptual artwork.
from PIL import Image
expected_documentary=[
 ('assets/photography/frontier-vi-moving-life-2022-03-04.webp',1088,1336,'5ad889a9fcee0fafdda64d82f0ea41a7024a2d94'),
 ('assets/photography/frontier-vi-fortune-is-home-2021-01-21.jpg',1080,1080,'0851a01ab92c064f26f7c706181471a10737ffca')]
doc_images=nf.select('.nf-documentary img')
check('Frontier VI documentary photo order',[img.get('src') for img in doc_images]==[x[0] for x in expected_documentary])
for path,width,height,expected_blob in expected_documentary:
 img=nf.select_one(f'.nf-documentary img[src="{path}"]')
 file=ROOT/path
 check('Frontier VI photo captions '+path,img is not None and bool(img.get('alt')) and img.get('width')==str(width) and img.get('height')==str(height) and img.find_parent('figure').find('figcaption') is not None and file.is_file())
 if file.is_file():
  raw=file.read_bytes()
  check('Frontier VI original photo bytes '+path,hashlib.sha1(b'blob '+str(len(raw)).encode()+bytes([0])+raw).hexdigest()==expected_blob)
  with Image.open(file) as photo: check('Frontier VI photo dimensions '+path,photo.size==(width,height))
video=nf.select_one('.nf-video iframe')
check('Frontier VI closing video',video is not None and video.get('src')=='https://www.youtube-nocookie.com/embed/_Fw4HDQGlbw' and video.has_attr('allowfullscreen') and bool(video.get('title')) and nf.select_one('.nf-video a[href="https://www.youtube.com/watch?v=_Fw4HDQGlbw"]') is not None)
check('Frontier VI only approved copy','[AUTHOR REVIEW' not in nf_source and '[FINAL ELEMENT' not in nf_source)
for img in nf.find_all('img'):
 src=img.get('src','')
 check('frontiers image '+src,src.startswith('assets/') and (ROOT/src).is_file() and bool(img.get('alt')))
for a in nf.select('a[href]'):
 href=a.get('href','')
 if href.startswith('#'):
  check('frontiers anchor '+href,nf.find(id=href[1:]) is not None)
 elif href.startswith('/') and href!='/':
  local=href[1:].split('#',1)[0]
  if local: check('frontiers absolute link '+href,(ROOT/local).is_file())
 elif href!='/' and not href.startswith(('https:','http:','mailto:')):
  local=href.split('#',1)[0]
  if local: check('frontiers relative link '+href,(ROOT/local).is_file())
# Cache-bust the editorial stylesheet with its own Git blob fingerprint.
nf_css=ROOT/'assets/new-frontiers.css'
raw_css=nf_css.read_bytes()
css_hash=hashlib.sha1(b'blob '+str(len(raw_css)).encode()+bytes([0])+raw_css).hexdigest()[:12]
check('frontiers CSS fingerprint',nf.find('link',href='assets/new-frontiers.css?v='+css_hash) is not None)
critical=nf.select_one('style#nf-media-critical')
critical_css=critical.get_text() if critical else ''
media_rules=[".nf-article .nf-documentary{box-sizing:border-box;width:100%;max-width:620px;margin:2rem auto 2.5rem}",".nf-documentary img{display:block;box-sizing:border-box;width:100%;max-width:100%;height:auto;border:1px solid #462a2b;border-radius:2px}",".nf-article .nf-video{box-sizing:border-box;width:100%;max-width:720px;margin:2.2rem auto 2.5rem}",".nf-video-frame{position:relative;box-sizing:border-box;width:100%;max-width:100%;aspect-ratio:16/9;background:#0b090a;border:1px solid #462a2b}",".nf-video-frame iframe{position:absolute;inset:0;width:100%;height:100%;border:0;display:block}"]
check('frontiers media sizing fallback',all(rule in critical_css and rule in raw_css.decode('utf-8') for rule in media_rules))
teaser=parsed['index.html'].select_one('.mu-frontiers-teaser a')
check('frontiers homepage teaser',teaser is not None and teaser.get('href')=='new-frontiers-in-social-justice.html')
for filename in ['index.html','portfolio.html','new-frontiers-in-social-justice.html']:
 nav_soup=BeautifulSoup((ROOT/filename).read_text(),'html.parser')
 nav=nav_soup.select_one('nav[aria-label="Main navigation"]')
 links=nav.find_all('a') if nav else []
 check(filename+' four destinations',[x.get_text(' ',strip=True) for x in links]==['Home','Photography','New Frontiers','My Grandfather’s Car'])
 expected={'index.html':'/','portfolio.html':'portfolio.html','new-frontiers-in-social-justice.html':'new-frontiers-in-social-justice.html'}[filename]
 check(filename+' active link',[x.get('href') for x in links if x.get('aria-current')=='page']==[expected])
signature=(ROOT/'assets/signature-header.png').read_bytes()
check('signature immutable Git blob',hashlib.sha1(b'blob '+str(len(signature)).encode()+bytes([0])+signature).hexdigest()=='8317c7e1cc776249f5b9ffa7c6dc864fb7e89c7f')

# Video release: preserve approved film IDs, native preview and explicit no autoplay.
from urllib.parse import urlparse, parse_qs
from collections import Counter
video_expected={'index.html':['2ViD6xX4fe4','j6mDC0QaW_s'],'grandfathers-car.html':['9aL1NHoD2y4','3qE0xqvURXU'],'athenian-tragedy/index.html':['2ViD6xX4fe4']}
for page,expected in video_expected.items():
 source=(ROOT/page).read_text(); soup=BeautifulSoup(source,'html.parser'); frames=soup.select('iframe')
 check(page+' exact native video order',[urlparse(x['src']).path.split('/')[-1] for x in frames]==expected)
 check(page+' no custom click facade',not soup.select('.vid-poster,.video-load') and 'autoplay=1' not in source)
 for frame in frames:
  url=urlparse(frame['src']); vid=url.path.split('/')[-1]; params=parse_qs(url.query)
  check(page+' native preview '+vid,url.netloc=='www.youtube-nocookie.com' and frame.get('loading')=='eager' and params.get('autoplay')==['0'] and params.get('playsinline')==['1'] and frame.has_attr('allowfullscreen') and bool(frame.get('title')))
  check(page+' video repeat policy '+vid,(params.get('loop')==['1'] and params.get('playlist')==[vid]) if vid=='3qE0xqvURXU' else 'loop' not in params)
  check(page+' YouTube fallback '+vid,soup.find('a',href='https://www.youtube.com/watch?v='+vid) is not None)
 check(page+' unique IDs',all(v==1 for v in Counter(x['id'] for x in soup.select('[id]')).values()))
watch=BeautifulSoup((ROOT/'athenian-tragedy/index.html').read_text(),'html.parser')
check('watch page canonical',watch.find('link',rel='canonical')['href']=='https://mathewursua.com/athenian-tragedy/' and len(watch.find_all('h1'))==1)
video_schema=json.loads(watch.find('script',type='application/ld+json').string)
check('watch page metadata',video_schema['@type']=='VideoObject' and video_schema['embedUrl'].endswith('/2ViD6xX4fe4') and video_schema['thumbnailUrl']==['https://i.ytimg.com/vi/2ViD6xX4fe4/hqdefault.jpg'])
check('watch page in sitemap','https://mathewursua.com/athenian-tragedy/' in urls)
for el in watch.select('[href],[src]'):
 for attr in ('href','src'):
  link=el.get(attr,'')
  if link.startswith('/') and not link.startswith('/#') and link!='/':
   path=ROOT/link.lstrip('/').split('#')[0];check('watch page local asset '+link,path.is_file() or (path/'index.html').is_file())
check('home watch page link',parsed['index.html'].find('a',href='/athenian-tragedy/') is not None)
check('home context links',all(parsed['index.html'].find('a',href=x) is not None for x in ['https://meantforbrains.wordpress.com/moving-life/#part-i','https://meantforbrains.wordpress.com/moving-life/#part-ii','https://meantforbrains.wordpress.com/about/','https://about.me/mathewursua','https://about.me/themathewursua']))

# Report
import tempfile
report=Path(tempfile.gettempdir())/'mathewursua-site-preflight-results.txt'
report.write_text('\n'.join(('PASS' if ok else 'FAIL')+' '+name+(' — '+str(info) if info and not ok else '') for name,ok,info in checks)+'\n'+f'\n{sum(x[1] for x in checks)} / {len(checks)} checks passed\n')
print(f'{sum(x[1] for x in checks)} / {len(checks)} checks passed; details: {report}')
for err in errors:print('ERROR',err)
sys.exit(1 if errors else 0)
