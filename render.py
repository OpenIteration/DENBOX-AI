from pathlib import Path
import html,json,subprocess,re,math,struct,wave,tempfile
from html import escape
def pdf_font(text):
 """(font, how lines are broken) of a PDF that shows this text. A PDF that would come out blank, as boxes or with letters in the wrong order is not made."""
 import unicodedata
 from reportlab.pdfbase import pdfmetrics
 from reportlab.pdfbase.ttfonts import TTFont
 offer='Ask for a Word document instead.'
 # writing from right to left, and Indic and related writing whose signs change places or join: reportlab sets letter after letter
 if re.search('[\u0590-\u08ff\u0900-\u0dff\u0f00-\u109f\u1780-\u17ff\ufb1d-\ufdff\ufe70-\ufefc]',text):raise RuntimeError('A PDF made here would show this writing wrongly, so none was made. '+offer)
 letters={ord(c) for c in set(text) if unicodedata.category(c)[0] in 'LN'};signs={ord(c) for c in set(text) if unicodedata.category(c)[0] in 'SP'};fit=[]
 for name,path in (('Harbor','/System/Library/Fonts/Supplemental/Arial.ttf'),('HarborWide','/System/Library/Fonts/Supplemental/Arial Unicode.ttf')):
  if name=='HarborWide' and not Path(path).is_file():break
  pdfmetrics.registerFont(TTFont(name,path))
  known=set(pdfmetrics.getFont(name).face.charToGlyph)
  if letters<=known:fit.append((len(signs-known),name))
  if fit and not fit[-1][0]:break
 if fit:return min(fit,key=lambda x:x[0])[1],'CJK' if re.search('[\u0e00-\u0eff\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef\U00020000-\U0003ffff]',text) else None
 raise RuntimeError('A PDF made here would show some of these letters as blanks or boxes, so none was made. '+offer)
SIGNS={'\u2705':'[yes]','\u2714':'[yes]','\u2713':'[yes]','\u2611':'[yes]','\u274c':'[no]','\u274e':'[no]','\u2716':'[no]','\u2717':'[no]','\u2718':'[no]','\u20b9':'INR ','\u2b50':'\u2605'}
def pdf_words(text,font):
 """The text with each sign that the font lacks written as a word, so that no empty box stands for it: a tick as [yes], another picture sign by its name."""
 import unicodedata
 from reportlab.pdfbase import pdfmetrics
 known=pdfmetrics.getFont(font).face.charToGlyph
 def word(c):
  kind=unicodedata.category(c)
  if ord(c) in known or kind[0] not in 'SP' and kind not in ('Cn','Co'):return c
  if '\U0001f1e6'<=c<='\U0001f1ff':return chr(ord(c)-0x1f1e6+65)   # a flag is written with the two letters of its country
  if '\U0001f3fb'<=c<='\U0001f3ff':return ''   # only the colour of the sign before it
  said=SIGNS.get(c,'')
  return said if said and all(ord(x) in known for x in said) else '['+unicodedata.name(c,'sign').lower()+']'
 text=re.sub('[\ufe00-\ufe0f\u200b\u200d\u2060\u20e3\U000e0020-\U000e007f]','',text)   # what only changes the look of the sign before it
 return ''.join(map(word,text))
def render(i,tools,d):
 import runpy
 title=d['title'][:160];parts=d['paragraphs'] if d.get('whole') else d['paragraphs'][:60]   # whole: the owner's earlier answer, every line of it
 files=[]
 with tempfile.TemporaryDirectory(dir='artifacts',prefix='making-') as folder:
  for ext in tools:
   f=Path(folder)/f'Harbor-{i}.{ext+'.wav' if ext in ('music','sound') else ext}'
   if isinstance(d.get('text'),str) and ext in ('txt','md','json','csv'):
    with f.open('w',encoding='utf-8',newline='') as w:w.write(d['text'])
   elif ext in ('txt','md'):
    f.write_text(('# ' if ext=='md' else '')+title+'\n\n'+'\n\n'.join(parts))
   elif ext=='json':
    f.write_text(json.dumps(dict(title=title,paragraphs=parts),ensure_ascii=False,indent=2))
   elif ext=='csv':
    import csv
    with f.open('w',newline='') as w:
     writer=csv.writer(w);writer.writerow(['Item','Value'])
     for label,val in d['rows']:
      assert isinstance(val,(int,float))
      writer.writerow([("'" if str(label).lstrip().startswith(('=','+','-','@')) else '')+str(label),val])
   elif ext=='pdf':
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    font,wrap=pdf_font(title+'\n'+'\n'.join(parts))
    heading=pdf_words(title,font)
    s=getSampleStyleSheet();b=s['BodyText'];b.fontName=font;b.fontSize=12;b.leading=19;s['Title'].fontName=font;b.wordWrap=s['Title'].wordWrap=wrap
    def page(c,doc):
     c.setFillColorRGB(.07,.32,.28);c.rect(72,785,450,4,fill=1,stroke=0);c.drawString(72,40,str(doc.page))
    def lines(x):return '<br/>'.join('\u00a0'*(len(l)-len(l.lstrip(' ')))+escape(re.sub(' (?= )','\u00a0',l.lstrip(' '))) for l in pdf_words(x,font).expandtabs(4).split('\n'))
    SimpleDocTemplate(str(f),title=title or 'Document').build(([Paragraph(escape(heading),s['Title']),Spacer(1,18)] if title else [])+[Paragraph(lines(x),b) for x in parts],onFirstPage=page,onLaterPages=page)
    assert f.read_bytes().rstrip().endswith(b'%%EOF')
   elif ext=='docx':
    from docx import Document
    a=Document()
    if title:a.add_heading(title,0)
    for x in parts:a.add_paragraph(x)
    a.save(f);assert Document(f).paragraphs[0].text==(title or parts[0])
   elif ext=='xlsx':
    from openpyxl import Workbook,load_workbook
    from openpyxl.styles import Font,PatternFill
    a=Workbook();s=a.active;s.append(['Item','Value']);s.freeze_panes='A2'
    for c in s[1]:c.font=Font(color='FFFFFF',bold=True);c.fill=PatternFill('solid',fgColor='13594B')
    for label,num in d['rows'][:200]:
     assert isinstance(num,(int,float)) and math.isfinite(num)
     s.append([str(label),num]);s.cell(s.max_row,1).data_type='s'
    assert s.max_row>1
    # no sum over rows of which one already calls itself a total or a sum: it would be counted twice
    total=not any(re.search(runpy.run_path('registry.py')['TOTAL'],str(label)) for label,_ in d['rows'][:200])
    if total:s.append(['Total',f'=SUM(B2:B{s.max_row})'])
    s.column_dimensions['A'].width=36;s.column_dimensions['B'].width=18
    a.save(f);assert not total or load_workbook(f).active.cell(s.max_row,2).data_type=='f'
   elif ext=='pptx':
    from pptx import Presentation
    from pptx.util import Pt
    a=Presentation()
    for j,x in enumerate(parts):
     slide=a.slides.add_slide(a.slide_layouts[1]);slide.shapes.title.text=title[:65]
     frame=slide.placeholders[1].text_frame;frame.text=x
     frame.paragraphs[0].font.size=Pt(18 if len(x)>180 else 24)
    a.save(f);assert len(Presentation(f).slides)==len(parts)
   elif ext=='tex':
    def esc(x):return ''.join((' ' if c==chr(92) else chr(92)+c if c in '{}$%&#_' else ' ' if c in '^~' else c) for c in x)
    f.write_text(r'\documentclass{article}\begin{document}\section*{'+esc(title)+'}\n'+'\n\n'.join(map(esc,parts))+r'\end{document}')
   elif ext=='zip':
    import zipfile
    with zipfile.ZipFile(f,'w') as z:z.writestr('Report.md','# '+title+'\n\n'+'\n\n'.join(parts))
    with zipfile.ZipFile(f) as z:assert z.testzip() is None
   elif ext=='html' and d.get('page'):
    f.write_text(runpy.run_path('textfile.py')['with_policy'](d['page'],'''<meta charset=utf-8><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; form-action 'none'; base-uri 'none'">'''))
   elif ext=='html':
    f.write_text('<!doctype html><meta charset=utf-8><style>body{font:18px/1.6 system-ui;max-width:750px;margin:auto;padding:6%;color:#185047}details{padding:14px;border-bottom:1px solid #ccc}</style><h1>'+escape(title)+'</h1>'+''.join(f'<details open><summary>Section {j+1}</summary>{escape(x)}</details>' for j,x in enumerate(parts)))
    assert '<details' in f.read_text()
   else:
    runpy.run_path('media.py')['make'](f,ext,d)
   assert f.stat().st_size>0
   files.append(f)
  for f in files:f.rename(Path('artifacts')/f.name)
  return [f.name for f in files]
