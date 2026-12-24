import re,subprocess,json,html,urllib.parse
UNFIT=r'@|://|/Users/|\d{8}|password|secret|token|api.key|private.key'   # words that are never searched for
def get(url):
 data=subprocess.check_output(['/usr/bin/curl','-q','-fsS','--max-filesize','1500000','--max-time','10','-A','HarborLocal/1.0 (interactive reference search)',url],stderr=subprocess.DEVNULL)
 return json.loads(data)
def wikipedia(term):
 """[title, text, address] of up to three articles."""
 pages=get('https://en.wikipedia.org/w/api.php?action=query&generator=search&gsrsearch='+urllib.parse.quote(term,safe='')+'&gsrlimit=3&prop=extracts&exintro=1&explaintext=1&exchars=450&format=json')['query']['pages']
 return [[p['title'],p.get('extract','')[:420],'https://en.wikipedia.org/?curid='+str(int(key))] for key,p in sorted(pages.items(),key=lambda t:t[1]['index'])]
def crossref(term):
 papers=get('https://api.crossref.org/works?query.title='+urllib.parse.quote(term,safe='')+'&rows=3&select=title,URL,published')['message']['items']
 return [[html.unescape(p['title'][0]),'',p['URL']] for p in papers if p.get('title') and p.get('URL','').startswith('https://doi.org/')]
def search(q,case=False):
 match=re.fullmatch(r'(?:search (?:the )?web for|search online for|research online|web search:|search wikipedia for)\s+([^\n]{2,180})',q.strip(),re.I)
 if not match:return None
 if case:return 'Web search is not used inside a legal case, to keep the case private, and nothing was sent. Use a normal chat, or say “enable online research” to look up regulations.'
 term=match.group(1)
 if re.search(UNFIT,term,re.I):return 'Please enter a short public topic only.'
 results=[]
 for ask in (wikipedia,crossref) if 'wikipedia' not in q.lower() else (wikipedia,):
  try:
   for found in ask(term):results.append('\n'.join(x for n,x in enumerate(found) if x or n!=1 or ask is wikipedia))
  except Exception:pass
 return 'Online reference results · '+term+'\n\n'+'\n\n'.join(results) if results else 'No online results available. Check your connection or try another public topic.'
