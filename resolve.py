import re
aliases={'sound effect':'sound','latex':'tex','zip':'zip','web app':'html','website':'html','interactive app':'html','image':'png','illustration':'png','video':'mp4','narration':'wav','spreadsheet':'xlsx','presentation':'pptx','pdf':'pdf','docx':'docx','word document':'docx','excel':'xlsx','xlsx':'xlsx','powerpoint':'pptx','pptx':'pptx','html':'html','png':'png','mp4':'mp4','wav':'wav','csv':'csv','txt':'txt','md':'md','text file':'txt','markdown file':'md','json file':'json','music':'music'}
# A format counts only when it is the thing being made: "make a short video of the sea", "save it as a PDF". A word that only
# mentions one ("this image", "my video", "a video call", "the attached pdf") or a question about one is left to the model.
_VERB=r'(?:create|generate|produce|make|draw|render|build|design|compose|draft|prepare|give|export|edit|revise|change|write|save|update)'
_FILLER=r'(?:(?:me|us|it|this|them|him|her)\s+)?(?:(?:up|out|just|only|also|now|please)\s+)*'
_ARTICLE=r'(?:a|an|another|one|some|two|three|four|five|\d+)'
_NAMES=r'(?:'+'|'.join(sorted(aliases,key=len,reverse=True))+r')'
_QUESTION=re.compile(r"^\W*(?:(?:so|and|but|also|ok(?:ay)?|hi|hey|hello|please)\W+)*(?:how|what(?:'s|\u2019s)?|whats|why|is|are|am|does|do|did|was|were|should|which|when|where|who|(?:can|could|may|shall|would|will)\s+(?:i|it|we|this|that))\b|\bhow\s+(?:do|can|should|would|could)\s+(?:i|you|we|one)\b",re.I)
# Words that end the name of the thing: what follows them says what it is about or where it goes, not what it is.
_ENDS=set('for of to from about on in into with without and or as that which who where showing explaining featuring depicting illustrating using so like based called titled named the my your our their his her this these those a an is are it i we you please'.split())
# "a video script", "a PDF parser", "my zip code": the thing wanted is the last word, not the format in front of it.
_NOT_A_FILE=set('script scripts caption captions description descriptions idea ideas title titles outline formula formulas code parser parsers reader viewer editor generator converter library function call calls interview copy content text tips advice plan review summary message email comment feedback link channel thumbnail quality format size problem issue tag tags'.split())
# "a PDF summary" or "a spreadsheet plan" is that file; "a video plan" or "a presentation outline" is writing about one.
_IN_A_FILE=set('outline copy plan review summary'.split())
# Named with no "a" before them ("create video of a cat"): only when the word stands alone, not in "make video calls".
_BARE=('video','image','illustration','presentation','powerpoint','spreadsheet','excel','word document')
# A picture or a video is promised only when nothing but these follows the word: "a video game" and "a video call" are not videos.
_AFTER_PICTURE=set('clip file now thanks today here'.split())
def _phrase(text):
 """The words that name the thing, from the start of text up to the first word or mark that ends a name."""
 words=[]
 for w in re.finditer(r"\s*([\w'\u2019-]+(?:\.\w+)*)",text):
  if w.start()!=(words[-1][1] if words else 0) or w[1].lower() in _ENDS or len(words)==8:break
  words.append((w[1].lower(),w.end()))
 return ' '.join(w for w,_ in words)
def _named(text):
 """The formats that text begins by naming as the thing itself."""
 phrase=_phrase(text);found=list(re.finditer(r'\b'+_NAMES+r'\b',phrase))
 if not found:return []
 tail=set(phrase[found[-1].end():].split());kinds=[aliases[x[0]] for x in found]
 if kinds[-1] in ('png','mp4'):
  if tail-_AFTER_PICTURE:return []
 elif tail&(_NOT_A_FILE-_IN_A_FILE if kinds[-1] in ('pdf','docx','xlsx','csv') else _NOT_A_FILE):return []
 return kinds[-1:] if len(set(kinds))>1 and kinds[-1] in ('png','mp4') else kinds
def _asked(s):
 """The formats one sentence asks to have made."""
 found=[];ends=[]
 def take(start,only=None):
  kinds=[k for k in _named(s[start:]) if not only or k in only]
  if kinds:found.extend(kinds);ends.append(start+len(_phrase(s[start:])))
 # "make me a short video", "give me a one page PDF"
 for m in re.finditer(r'\b('+_VERB+r')\s+'+_FILLER+_ARTICLE+r'\s+',s,re.I):
  # "give me an image of the market" and "write a picture book" are not orders for a picture.
  take(m.end(),None if m[1].lower() in ('create','generate','produce','make','draw','render','edit') else set(aliases.values())-{'png','mp4'})
 # "export CSV", "make music"
 for m in re.finditer(r'\b(?:create|generate|produce|make|export|compose)\s+'+_FILLER+r'(?=(?:pdf|docx|xlsx|pptx|csv|json|html|png|mp4|music|narration|latex|sound effect)\b)',s,re.I):take(m.end())
 # "create video of a cat", "make spreadsheet for my budget"
 for m in re.finditer(r'\b(?:create|generate|produce|make|draw|render|build)\s+'+_FILLER+r'(?=(?:'+'|'.join(_BARE)+r')\b)',s,re.I):
  if _phrase(s[m.end():]) in _BARE:take(m.end())
 # "save it as a PDF", "put this into a Word document", "export my notes to CSV"
 if re.search(r'\b'+_VERB+r'\b|\bput\b',s,re.I):
  for m in re.finditer(r'\b(as|into|in)\s+(?:(an?)\s+)?',s,re.I):
   if m[1].lower()!='in':take(m.end())
   elif m[2]:take(m.end(),set(aliases.values())-{'png','mp4'})
  for m in re.finditer(r'\b(?:export|save)\b[^.?!]*?\bto\s+(?:an?\s+)?',s,re.I):take(m.end())
  # "give me the report in PDF": only at the end of a sentence or before "format"; "in Excel" alone names the program
  for m in re.finditer(r'\bin\s+(?:(pdf|docx|csv)(?:\s+(?:format|form))?|(excel|xlsx|pptx|powerpoint)\s+format)\s*(?=$|[.,!?])',s,re.I):found.append(aliases[(m[1] or m[2]).lower()])
 # "a PDF and a Word document"
 for end in ends:   # the list grows while it is read, so a third one is found too
  if m:=re.match(r'\s*(?:,\s*(?:and\s+)?|and\s+|&\s*|plus\s+)(?:also\s+)?(?:as\s+)?(?:'+_ARTICLE+r'\s+)?',s[end:],re.I):take(end+m.end())
 return found
def explicit(q):
 if re.search(r"\b(not|without|except|avoid|never|explain|how to|don.t)\b",q,re.I) or re.search(r"\b(convert|turn)\b",q,re.I):return []
 asked=[s for s in re.split(r'(?<=[.!?;])\s+|\n+',q) if not _QUESTION.search(s)]
 # Code that is asked for is written in the chat, whatever format it works on: "write a function to parse HTML".
 if any(re.search(r'\b(?:write|create|make|give|show|generate|need|want)\s+'+_FILLER+r'(?:(?:a|an|some|the)\s+)?(?:(?!(?:for|of|to|from|about|with|and|that|this|my)\b)[\w+#-]+\s+){0,3}(?:functions?|scripts?|quer(?:y|ies)|code|commands?|snippets?|regex)\b',s,re.I) for s in asked):return []
 found=list(dict.fromkeys(k for s in asked for k in _asked(s)))
 # Something to play with is a web page, decided here rather than guessed by the model each time: "make me a snake game
 # I can play" went to a page on one run and to code in the chat on the next (15 Dec 2026). Only when the game or quiz is the
 # thing to be made: a list of board games, a plan for a quiz night and a "game plan" are left to the model.
 if not found and any(_plays(s) for s in asked):return ['html']
 return found
def _plays(s):
 """True when a sentence asks to make a game, quiz, puzzle or simulation: that word is the last one of the thing named after the verb."""
 for m in re.finditer(r'\b(?:make|build|create|code|program|design)\s+'+_FILLER+r'(?:(?:'+_ARTICLE+r'|the|my|our|this)\s+)?(?:(?:new|own)\s+)*',s,re.I):
  words=_phrase(s[m.end():]).split()
  while words and words[-1] in _AFTER_PICTURE:words.pop()
  if re.search(r'(?:^|[\s-])(?:games?|quiz(?:zes)?|puzzles?|simulators?|simulations?)(?: (?:app|page))?$',' '.join(words)):return True
 return False

# "save that as a PDF": the whole message asks for nothing but the last answer as a file, so that answer is taken as it stands
_SAVE_VERB=r'(?:save|export|put|turn|convert|make|give me|send me|write|download)'
_EARLIER=r'(?:it|this|that|(?:this|that|the|your)(?:\s+(?:last|previous|above|whole|same))?\s+(?:answer|reply|response|text|letter|e-?mail|message|summary|list|poem|story|report|draft|recipe|plan))'
_SAVE=re.compile(r'^\W*(?:(?:ok(?:ay)?|thanks|great|good|perfect|now|and|also|so)\W+)*(?:please\s+)?(?:(?:can|could|would|will)\s+you\s+)?(?:please\s+)?'
 r'(?:'+_SAVE_VERB+r'\s+(?:me\s+)?'+_EARLIER+r'(?:\s+(?:again|also|now))?\s+(?:(?:as|in|into|to)\s+)?|(?:'+_SAVE_VERB+r'\s+)?(?:(?:the\s+)?same\s+)?(?:as|into|in|to)\s+)'
 r'(?:an?\s+)?(pdf|docx|word)(?:\s+(?:file|document|doc|version|format))?(?:\s+(?:too|as well|please|for me|now|instead))*\W*$',re.I)
def saves_earlier(q):
 """'pdf' or 'docx' when the words ask only for the answer before as such a file, else ''."""
 m=_SAVE.match(q.strip())
 return '' if not m else 'pdf' if m[1].lower()=='pdf' else 'docx'

_COUNTS=dict(one=1,two=2,three=3,four=4,five=5,six=6,seven=7,eight=8,nine=9,ten=10,eleven=11,twelve=12,fifteen=15,twenty=20,thirty=30)
def length(q):
 """(slides, words) that a request names, 0 where it names none. A page counts as 400 words."""
 def count(unit):
  m=re.search(r'(?<![\w.,])(\d{1,3}(?:[,.]\d{3})+|\d{1,6}|'+'|'.join(_COUNTS)+r')[\s-]*(?:(?:content|short|brief)\s+)?'+unit+r'\b',q,re.I)
  return 0 if not m else _COUNTS.get(m[1].lower()) or int(re.sub(r'\D','',m[1]) or 0)
 return count(r'slides?'),count(r'words?') or 400*count(r'pages?')

def names_a_file(q):
 """True when the words of a request point at a file: 'save it as a text file', 'export my notes', 'a .md document'.
 Used to check the model's own guess that a plain text file was asked for, when the request names no format."""
 return bool(re.search(r"\b(files?|documents?|save[ds]?|saving|export(?:ed|s)?|downloads?|attachments?|txt|markdown|md|readme)\b|\.(?:txt|md)\b",q,re.I))

def revises(q):
 """True when the words ask for a change to an earlier video."""
 return bool(re.search(r'\b(extend|longer|slow down|mute|remove the audio from)\b',q,re.I) and re.search(r'\b(video|clip|mp4|footage)\b',q,re.I) and not re.search(r"\b(how|not|don.t|explain|why)\b",q,re.I))
