import re,subprocess,json,html,urllib.parse
def search(q,case=False):
 match=re.fullmatch(r'(?:search (?:the )?web for|search online for|research online|web search:|search wikipedia for)\s+([^\n]{2,180})',q.strip(),re.I)
 if not match:return None
 if case:return 'Web search is not used inside a legal case, to keep the case private, and nothing was sent. Use a normal chat, or say “enable online research” to look up regulations.'
 term=match.group(1)
 if re.search(r'@|://|/Users/|\d{8}|password|secret|token|api.key|private.key',term,re.I):return 'Please enter a short public topic only.'
 def get(url):
  data=subprocess.check_output(['/usr/bin/curl','-q','-fsS','--max-filesize','1500000','--max-time','10','-A','HarborLocal/1.0 (interactive reference search)',url],stderr=subprocess.DEVNULL)
  return json.loads(data)
 query=urllib.parse.quote(term,safe='')
 results=[]
 try:
  pages=get('https://en.wikipedia.org/w/api.php?action=query&generator=search&gsrsearch='+query+'&gsrlimit=3&prop=extracts&exintro=1&explaintext=1&exchars=450&format=json')['query']['pages']
  for key,p in sorted(pages.items(),key=lambda t:t[1]['index']):
   results.append(p['title']+'\n'+p.get('extract','')[:420]+'\nhttps://en.wikipedia.org/?curid='+str(int(key)))
 except Exception:pass
 if 'wikipedia' not in q.lower():
  try:
   papers=get('https://api.crossref.org/works?query.title='+query+'&rows=3&select=title,URL,published')['message']['items']
   for p in papers:
    if p.get('URL','').startswith('https://doi.org/'):results.append(html.unescape(p['title'][0])+'\n'+p['URL'])
  except Exception:pass
 return 'Online reference results · '+term+'\n\n'+'\n\n'.join(results) if results else 'No online results available. Check your connection or try another public topic.'
