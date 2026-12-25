import json
formats={'pdf':'PDF report','docx':'Word document','xlsx':'numeric workbook with total','pptx':'editable presentation','png':'generate or edit a picture','wav':'speech narration','music':'instrumental melody','mp4':'short video with audio','csv':'comma separated values','txt':'plain text','json':'structured text','md':'Markdown','html':'website or interactive standalone application','tex':'LaTeX article','zip':'ZIP of article source files','sound':'short synthesized sound effect'}
registry={k:dict(description=v,permissions=['write owned artifact'],operation=['create','revise'],input={'title':'str','paragraphs':'list[str]'},output={'name':'managed basename','extension':('wav' if k in ('music','sound') else k)},minimumGiB={'png':13,'mp4':24}.get(k,1),timeout=530 if k=='mp4' else 300,cancel='terminate owned process group',failure='discard temporary file') for k,v in formats.items()}
for k in ('csv','xlsx'):registry[k]['input']['rows']='list[[str,number]]'
registry['music']['input']['notes']='list[int]'
registry['mp4']['input']['motion']='str'
registry['png']['input']['visual']='str'
def check(tools,d):
 if not tools or not set(tools)<=formats.keys() or len(tools)>12:raise ValueError('Unsupported plan')
 if not isinstance(d.get('title'),str) or not isinstance(d.get('paragraphs'),list) or not all(isinstance(t,str) for t in d['paragraphs']):raise ValueError('Unexpected content')
 if any(k in tools for k in ('xlsx','csv')) and not (tools==['csv'] and isinstance(d.get('text'),str)) and not isinstance(d.get('rows'),list):raise ValueError('Missing rows')
if __name__=='__main__':print(json.dumps(registry,indent=2))

# a label that says its row is a total of others. A spreadsheet adds its own sum (render.py), which would count such a row twice
TOTAL=r'(?i)^\W*(?:(?:grand|sub)[\s-]*)?(?:total|sum)\b|^\W*(?:gesamt(?:summe|betrag|kosten)?|summe|insgesamt|zwischensumme)\b'
def numeric_rows(rows):
 import math,re
 if not isinstance(rows,list) or not rows or len(rows)>202:raise ValueError('Expected one to 200 items')
 result=[]
 for j,pair in enumerate(rows):
  if isinstance(pair,dict):pair=[pair.get('label',pair.get('item')),pair.get('number',pair.get('value'))]
  if not isinstance(pair,list) or len(pair)!=2:raise ValueError('Invalid item')
  label,num=pair
  if not isinstance(label,str) or not label.strip():raise ValueError('Missing label')
  if isinstance(num,str):
   if j==0 and num.lower() in ('amount','cost','value','price','number'):continue
   value=num.strip().lstrip('$').strip()
   if not re.fullmatch(r'[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?',value):raise ValueError('Expected decimal number')
   num=float(value.replace(',',''))
  if type(num) not in (int,float) or abs(num)>1e100 or not math.isfinite(num):raise ValueError('Invalid value')
  if j==len(rows)-1 and result and re.search(TOTAL,label) and math.isclose(num,sum(x[1] for x in result),rel_tol=.05,abs_tol=.01):continue   # also one that the model added up a little wrong
  result.append([label,num])
 if not 1<=len(result)<=200:raise ValueError('Invalid row count')
 return result

# Picture and video making need optional engines that are not part of every installation. Only offer what is here.
from pathlib import Path as _P
OPTIONAL={'png':('image/bin/mflux-generate-flux2','flux'),'mp4':('video/bin/ltx-2-mlx','ltx','gemma','image/bin/mflux-generate-flux2','flux')}
missing={k for k,need in OPTIONAL.items() if not all(_P(n).exists() for n in need)}
for _k in missing:formats.pop(_k,None)
def without(name):return {'png':'Making pictures','mp4':'Making videos'}[name]+' needs an optional engine that is not installed in this copy of DENBOX AI, so nothing was made. Documents, spreadsheets, slides, speech and web pages work.'
def unable(q,past):
 """What to say at once when everything a message plainly asks for needs an engine that is not here, or ''. No model is needed for that."""
 import json,runpy
 words=runpy.run_path('resolve.py');tools=words['explicit'](q)
 if words['revises'](q) and any(n.endswith('.mp4') for *_,fs in past for n in json.loads(fs or '[]')):tools=['mp4']
 return without(tools[0]) if tools and set(tools)<=missing else ''
