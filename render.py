from pathlib import Path
import html,json,subprocess,re,math,struct,wave,tempfile
from html import escape
def render(i,tools,d):
 title=d['title'][:160];parts=d['paragraphs'][:16]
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
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    pdfmetrics.registerFont(TTFont('Harbor','/System/Library/Fonts/Supplemental/Arial.ttf'))
    s=getSampleStyleSheet();b=s['BodyText'];b.fontName='Harbor';b.fontSize=12;b.leading=19;s['Title'].fontName='Harbor'
    def page(c,doc):
     c.setFillColorRGB(.07,.32,.28);c.rect(72,785,450,4,fill=1,stroke=0);c.drawString(72,40,str(doc.page))
    SimpleDocTemplate(str(f),title=title).build([Paragraph(escape(title),s['Title']),Spacer(1,18)]+[Paragraph(escape(x),b) for x in parts],onFirstPage=page,onLaterPages=page)
    assert f.read_bytes().rstrip().endswith(b'%%EOF')
   elif ext=='docx':
    from docx import Document
    a=Document();a.add_heading(title,0)
    for x in parts:a.add_paragraph(x)
    a.save(f);assert Document(f).paragraphs[0].text==title
   elif ext=='xlsx':
    from openpyxl import Workbook,load_workbook
    from openpyxl.styles import Font,PatternFill
    a=Workbook();s=a.active;s.append(['Item','Value']);s.freeze_panes='A2'
    for c in s[1]:c.font=Font(color='FFFFFF',bold=True);c.fill=PatternFill('solid',fgColor='13594B')
    for label,num in d['rows'][:200]:
     assert isinstance(num,(int,float)) and math.isfinite(num)
     s.append([str(label),num]);s.cell(s.max_row,1).data_type='s'
    assert s.max_row>1
    s.append(['Total',f'=SUM(B2:B{s.max_row})']);s.column_dimensions['A'].width=36;s.column_dimensions['B'].width=18
    a.save(f);assert load_workbook(f).active.cell(s.max_row,2).data_type=='f'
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
    import runpy
    f.write_text(runpy.run_path('textfile.py')['with_policy'](d['page'],'''<meta charset=utf-8><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; form-action 'none'; base-uri 'none'">'''))
   elif ext=='html':
    f.write_text('<!doctype html><meta charset=utf-8><style>body{font:18px/1.6 system-ui;max-width:750px;margin:auto;padding:6%;color:#185047}details{padding:14px;border-bottom:1px solid #ccc}</style><h1>'+escape(title)+'</h1>'+''.join(f'<details open><summary>Section {j+1}</summary>{escape(x)}</details>' for j,x in enumerate(parts)))
    assert '<details' in f.read_text()
   else:
    import runpy
    runpy.run_path('media.py')['make'](f,ext,d)
   assert f.stat().st_size>0
   files.append(f)
  for f in files:f.rename(Path('artifacts')/f.name)
  return [f.name for f in files]
