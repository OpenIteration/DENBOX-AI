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
# The same in the languages that the small models know best. The whole message again, so anything else in it goes to the model.
_KIND=r'\s*[-\u2011]?\s*(?P<kind>pdf|docx|word)'
_SAVE_ELSEWHERE=re.compile(r'^\W*(?:'+'|'.join((
 r'(?:bitte\s+)?(?:speicher[en]?|sichere|exportiere|mach|gib\s+mir|schreib)\s+(?:mir\s+)?(?:bitte\s+)?(?:das|dies|es|(?:die|diese|deine)\s+(?:letzte\s+)?antwort|(?:den|diesen)\s+(?:text|brief))\s+(?:bitte\s+)?(?:als|in)\s+(?:eine?\s+)?'+_KIND.replace('kind','de')+r'(?:[-\s]?(?:datei|dokument))?(?:\s+(?:ab|bitte|speichern))*',
 r'(?:enregistre|sauvegarde|exporte|mets|convertis)(?:z)?(?:-(?:le|la|moi\s+(?:ça|cela)))?(?:\s+(?:ça|cela|ceci|(?:la|cette|ta|votre)\s+réponse|(?:le|ce)\s+texte))?\s+(?:en|au\s+format|comme)\s+(?:un\s+)?(?:fichier\s+|document\s+)?'+_KIND.replace('kind','fr'),
 r'(?:guárdalo|guardalo|guárdala|expórtalo|(?:guarda|exporta|pon|convierte)\s+(?:esto|eso|(?:la|esta|tu)\s+respuesta|(?:el|este)\s+texto))\s+(?:como|en|a)\s+(?:un\s+)?(?:archivo\s+|documento\s+)?'+_KIND.replace('kind','es'),
 r'(?:salvalo|salvala|esportalo|(?:salva|esporta|metti)\s+(?:questo|ciò|(?:la|questa|tua)\s+risposta|(?:il|questo)\s+testo))\s+(?:come|in)\s+(?:un\s+)?(?:file\s+|documento\s+)?'+_KIND.replace('kind','it'),
 r'(?:salv[ae]|guard[ae]|export[ae])(?:-[oa])?(?:\s+(?:isso|isto|(?:a|essa|esta)\s+resposta|(?:o|esse|este)\s+texto))?\s+(?:como|em)\s+(?:um\s+)?(?:arquivo\s+|ficheiro\s+|documento\s+)?'+_KIND.replace('kind','pt'),
 r'(?:sla|bewaar|exporteer)\s+(?:dit|dat|het(?:\s+antwoord)?|deze\s+tekst)\s+(?:op\s+)?als\s+(?:een\s+)?'+_KIND.replace('kind','nl')+r'(?:[-\s]?(?:bestand|document))?(?:\s+op)?',
 r'сохрани(?:те)?\s+(?:это|ответ|этот\s+(?:ответ|текст)|текст)\s+(?:как|в)\s+(?:формате\s+|файл\s+)?'+_KIND.replace('kind','ru'),
 r'zapisz\s+(?:to|tę\s+odpowiedź|ten\s+tekst)\s+(?:jako|w)\s+(?:plik\s+)?'+_KIND.replace('kind','pl'),
 r'(?:これ|それ|この回答|その回答)を'+_KIND.replace('kind','ja')+r'\s*(?:ファイル)?(?:として|に|で)\s*(?:保存)?して(?:ください|下さい)?',
 r'(?:请)?(?:把|将)?(?:它|这个|这|那个|上面的(?:回答|内容)|这个回答)?(?:保存|存|导出|转换)(?:为|成)\s*'+_KIND.replace('kind','zh')+r'\s*(?:文件|文档)?',
 r'(?:이것을|그것을|이걸|그걸|이\s*답변을|그\s*답변을)\s*'+_KIND.replace('kind','ko')+r'\s*(?:파일)?(?:로|으로)\s*(?:저장|변환)해(?:\s*(?:줘|주세요))?'))+r')\W*$',re.I)
def saves_earlier(q):
 """'pdf' or 'docx' when the words ask only for the answer before as such a file, else ''."""
 m=_SAVE.match(q.strip()) or _SAVE_ELSEWHERE.match(q.strip())
 return '' if not m else 'pdf' if next(filter(None,m.groups())).lower()=='pdf' else 'docx'

_COUNTS=dict(one=1,two=2,three=3,four=4,five=5,six=6,seven=7,eight=8,nine=9,ten=10,eleven=11,twelve=12,fifteen=15,twenty=20,thirty=30)
# A count is a length to write only when it belongs to the thing being made: "a 10 slide deck", "make 12 slides", "500 words long".
# A count of what is there already ("this 20 page report", "my 50 slides", "the first 10 pages") sets nothing. A count that is read with
# less certainty ("in 3 pages", ", 10 slides") counts only as far as it can be made in one go, so nothing is ever refused because of it.
_NUMBER=r'(?<![\w.,-])(\d{1,3}(?:[,.]\d{3})+|\d{1,6}|'+'|'.join(_COUNTS)+r')'
_ROUGHLY=r'(?:(?:\b(?:about|around|roughly|approximately|approx|exactly|at least|at most|up to|under|no more than|max(?:imum)?(?: of)?|only|just|some|a total of)|~)\s*)+$'
_ASK=r'\b(?:(?:write|make|create|generate|produce|prepare|draft|compose|build|design|give|want|need|would like|[\'\u2019]d like)(?:\s+(?:me|us|it))?(?:\s+(?:up|out|just|now|please))?|(?:should|must|needs to|has to)\s+be)\s+'
_START=r'^\W*(?:(?:please|and|now|also|so|then|ok(?:ay)?)\W+)*'
_THINGS=r'(?:pdf|docx|document|doc|file|report|essay|story|article|letter|speech|presentation|deck|powerpoint|pptx|slideshow|text|post|e-?mail|summary|poem)s?'
_ONE=r'\b(?:a|an|another)\s+(?:(?!(?:my|your|our|his|her|their|its|this|these|that|those|the|first|last|next|previous|of|from|about|on|for|with|in|to|and|or|at|by|'+_THINGS+r')\b)[\w-]+\s+){0,2}$'
def _belongs(before,number,unit,after):
 """2 when the count clearly is the length of the thing to be made, 1 when it probably is, 0 when it is not or cannot be told."""
 clause=re.split(r'[.!?;](?=\s)|\n',re.sub(r'\bapprox\.','approx',before,flags=re.I))[-1].lower()
 lead=re.sub(_ROUGHLY,'',clause);after=after.lower();one=number in ('1','one');plural=unit.lower().endswith('s') or one
 # "30 words per slide", "one slide per chapter", "5 slides of 40 words": a share, not the length of the whole
 if re.match(r'\s+(?:per\b|each\b(?!\s+(?:with|containing|having|showing|covering)\b)|every\b|(?:on|for|in)\s+(?:each|every)\b|(?:a|an)\s+(?:slide|page)\b)',after) or unit.lower().startswith('word') and re.search(r'\b(?:slides?|pages?)\s+(?:of|with)\s+$',lead):return 0
 after=re.sub(r'^\s+(?:of|with)\s+(?:(?:about|around|roughly|at most|up to)\s+)?\d+\s+words?\b(?:\s+each\b)?','',after)
 lead=re.sub(r'\d+\s+words?\s+(?:per|each|a|(?:on|for|in)\s+(?:each|every))\s+(?:slide|page)\s*(?:,|and|,\s*and)\s+$','',lead)
 # "these 30 pages into …", "30 pages of the contract", "I need 10 pages checked": what is there already
 if re.match(r'(?:\s+[\w\'\u2019-]+){0,3}?\s+(?:into|shorter|summari[sz]ed|condensed|shortened|translated|converted|checked|proofread|reviewed)\b',after) or re.match(r'\s+of\s+(?:the|this|these|that|those|my|your|our|his|her|their|its)\b',after):return 0
 if plural and re.search(_ASK+r'$',lead):return 2
 if m:=re.search(_ONE,lead):
  if re.search(r'(?:'+_ASK+r'|'+_START+r'|\b(?:as|into)\s+)$',lead[:m.start()]):return 2
 if re.match(r'\s*(?:long|in length)\b(?=\s*(?:[.,;!?)]|$|(?:about|on|for|and|please|in|with|so)\b))',after) and re.search(_ASK+r'|\b(?:keep|write|make|create)\b',clause) \
    and not re.search(r'\b(?:is|are|was|were|runs|my|your|our|his|her|their|its|this|these|that|those|the|first|last)\s+$',lead):return 2
 if re.search(_ASK+r'(?:a|an|another)\s+(?:[\w-]+\s+)?(?!summar)'+_THINGS+r'\s+(?:that|which)\s+is\s+$',lead) and re.match(r'\s*long\b',after):return 2
 if not plural:return 0
 # "a report of 500 words", "a presentation with 20 slides"
 if m:=re.search(r'\b('+_THINGS+r')(?:\s+(?:about|on|for)\s+[\w\'\u2019 -]{1,40}?)?\s+(of|with)\s+$',lead):
  front=lead[:m.start()]
  if re.search(r'\b(?:the|this|that|these|those|my|your|our|his|her|their|attached)\s+(?:[\w-]+\s+)?$',front) or m[2]=='of' and m[1].startswith('summar') and not unit.lower().startswith('word') or re.match(r'\s+of\b',after):return 0
  made=re.search(_ASK+r'(?:a|an|another)\s+(?:[\w-]+\s+)?$',front) and not m[1].startswith('summar')
  return 2 if made and (unit.lower().startswith('word') or unit.lower().startswith('slide') and re.match(r'presentation|deck|powerpoint|pptx|slideshow',m[1])) else 1
 if re.match(r'\s+of\b',after):return 0
 # "cut it to 500 words", "in 3 pages", "keep it under 200 words"
 if re.search(r'\b(?:into|to|in|within|keep\s+(?:it|them|that))\s+$',lead):return 1
 # "Bees, 10 slides." and "12 slides about bees"
 alone=r'\s*(?:(?:max(?:imum)?|in total|total|or so|or less|or fewer)\b|(?:long|in length|please)?\s*(?:[.;!?)]|$))'
 if re.search(r'[,(:\u2013\u2014]\s*$|\s-\s+$',lead) and re.match(alone,after):return 1
 if re.fullmatch(_START,lead) and (re.match(alone,after) or re.match(r'\s+(?:about|on)\b',after)):return 1
 return 0
def length(q):
 """(slides, words) that a request names for what is to be made, 0 where it names none. A page counts as 400 words."""
 def count(unit,most):
  for m in re.finditer(_NUMBER+r'[\s-]*(?:(?:content|short|brief)\s+)?('+unit+r')\b(?!\s+(?:documents?|docs?|files?)\b)',q,re.I):
   value=_COUNTS.get(m[1].lower()) or int(re.sub(r'\D','',m[1]) or 0);sure=_belongs(q[:m.start()],m[1].lower(),m[2],q[m.end():])
   if sure==2 or sure==1 and value<=most:return value
  return 0
 return count(r'slides?',40),count(r'words?',3000) or 400*count(r'pages?',7)

# What a file, a table, a presentation or a document is called in other languages. It only decides whether the model is asked if a file is wanted.
_FILE_ELSEWHERE=re.compile(r'\b(?:\w*datei(?:en)?|tabelle|präsentation|dokument|folien|fichier|tableur|présentation|diaporama|diapositives|archivo|documento|presentación|diapositivas|hoja\s+de\s+cálculo|presentazione|foglio\s+(?:di\s+calcolo|elettronico)|arquivo|ficheiro|apresentação|planilha|bestand|presentatie|rekenblad|plik|prezentacj\w+|arkusz|soubor|prezentac\w+|tabulk\w+|dosya\w*|sunum\w*|belge\w*|файл\w*|таблиц\w*|презентаци\w*|документ\w*)\b'
 r'|ملف|مستند|عرض تقديمي|קובץ|מסמך|מצגת|फ़ाइल|फ़ाइल|फाइल|दस्तावेज|प्रस्तुति|ไฟล์|เอกสาร|ファイル|エクセル|ワード|パワーポイント|プレゼン|スライド|文書|文件|文档|文檔|檔案|表格|幻灯片|演示文稿|簡報|파일|문서|엑셀|워드|파워포인트|프레젠테이션',re.I)
_ENGLISH=re.compile(r"\b(?:the|what|how|why|you|your|my|and|with|this|that|please|make|create|write|does|when)\b",re.I)
def elsewhere(q):
 """True when a message that is not in English names a file, or a program that files are made for: 'Erstelle eine Excel-Tabelle'. The model then says whether one is wanted."""
 return not _ENGLISH.search(q) and bool(_FILE_ELSEWHERE.search(q) or re.search(r'(?<![A-Za-z])(?:excel|powerpoint|word|pdf|docx|xlsx|pptx|csv)(?![A-Za-z])',q,re.I))
def names_a_file(q):
 """True when the words of a request point at a file: 'save it as a text file', 'export my notes', 'a .md document'.
 Used to check the model's own guess that a plain text file was asked for, when the request names no format."""
 return bool(re.search(r"\b(files?|documents?|save[ds]?|saving|export(?:ed|s)?|downloads?|attachments?|txt|markdown|md|readme)\b|\.(?:txt|md)\b",q,re.I)) or elsewhere(q)

def revises(q):
 """True when the words ask for a change to an earlier video."""
 return bool(re.search(r'\b(extend|longer|slow down|mute|remove the audio from)\b',q,re.I) and re.search(r'\b(video|clip|mp4|footage)\b',q,re.I) and not re.search(r"\b(how|not|don.t|explain|why)\b",q,re.I))
