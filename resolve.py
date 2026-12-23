import re
aliases={'sound effect':'sound','latex':'tex','zip':'zip','web app':'html','website':'html','interactive app':'html','image':'png','illustration':'png','video':'mp4','narration':'wav','spreadsheet':'xlsx','presentation':'pptx','pdf':'pdf','docx':'docx','word document':'docx','excel':'xlsx','xlsx':'xlsx','powerpoint':'pptx','pptx':'pptx','html':'html','png':'png','mp4':'mp4','wav':'wav','csv':'csv','txt':'txt','md':'md','text file':'txt','markdown file':'md','json file':'json','music':'music'}
def explicit(q):
 if not re.search(r'\b(create|generate|produce|make|draw|give|export|edit|revise|change|write|save|turn|update|render|build|convert)\b',q,re.I) or re.search(r"\b(not|without|except|avoid|never|explain|how to|don.t)\b",q,re.I):return []
 if re.search(r"\b(convert|turn)\b",q,re.I):return []
 found=list(dict.fromkeys(aliases[x.lower()] for x in re.findall(r'\b('+'|'.join(aliases)+r')\b',q,re.I)))
 # Something to play with is a web page, decided here rather than guessed by the model each time: "make me a snake game
 # I can play" went to a page on one run and to code in the chat on the next (15 Dec 2026). Not "write" (a review of a
 # game) and not a "game plan".
 if not found and re.search(r'\b(make|build|create|code|program|design)\b',q,re.I) and re.search(r'\b(games?(?!\s+plans?)|quiz(?:zes)?|puzzles?|simulators?|simulations?)\b',q,re.I):return ['html']
 return found

def names_a_file(q):
 """True when the words of a request point at a file: 'save it as a text file', 'export my notes', 'a .md document'.
 Used to check the model's own guess that a plain text file was asked for, when the request names no format."""
 return bool(re.search(r"\b(files?|documents?|save[ds]?|saving|export(?:ed|s)?|downloads?|attachments?|txt|markdown|md|readme)\b|\.(?:txt|md)\b",q,re.I))

def revises(q):
 """True when the words ask for a change to an earlier video."""
 return bool(re.search(r'\b(extend|longer|slow down|mute|remove the audio from)\b',q,re.I) and re.search(r'\b(video|clip|mp4|footage)\b',q,re.I) and not re.search(r"\b(how|not|don.t|explain|why)\b",q,re.I))
