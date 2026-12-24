from html import escape
from itertools import islice
ROWS=1000   # a preview: more of it would keep the window waiting
COLUMNS,MOST=100,1_500_000   # and of a sheet: one formatted cell far to the right would otherwise make hundreds of megabytes
rest=lambda what:'<p><b>This preview shows the first %s. Save a copy to see all of it.</b></p>'%what
def sheet(f):
 """The first sheet as a table: numbers as they were saved, and a sum saved without its result worked out from the cells above."""
 import re
 from openpyxl import load_workbook
 from openpyxl.utils import column_index_from_string as column
 read=[]
 for cached in (True,False):
  book=load_workbook(f,read_only=True,data_only=cached);s=book.active
  read.append(list(islice(s.iter_rows(max_col=COLUMNS+1,values_only=True),ROWS+1)) if hasattr(s,'iter_rows') else []);book.close()
 rows=[list(r) for r in read[0]];wide=any(len(r)>COLUMNS and r[COLUMNS] is not None for r in read[1])
 unsaved=[]   # every formula without a result is put in first, so that a sum over a later one is not taken for a sum over nothing
 for row,under in zip(rows,read[1]):
  for k,(value,formula) in enumerate(zip(row,under)):
   if value is None and isinstance(formula,str) and formula.startswith('='):row[k]=formula;unsaved.append((row,k))
 for row,k in unsaved:
  if m:=re.fullmatch(r'=SUM\(([A-Z]{1,3})(\d+):([A-Z]{1,3})(\d+)\)',row[k]):
   a,top,b,bottom=column(m[1]),int(m[2]),column(m[3]),int(m[4])
   cells=[x for r in rows[top-1:bottom] for x in r[a-1:b]]
   # only where every cell is known: not a formula or an error as text, and not a date
   if bottom<=len(rows) and b<=COLUMNS and all(x is None or type(x) in (int,float,bool) or isinstance(x,str) and not x.startswith(('=','#')) for x in cells):
    total=sum(x for x in cells if type(x) in (int,float));row[k]=round(total,10) if isinstance(total,float) else total
 for row in rows:
  del row[COLUMNS:]
  while row and row[-1] is None:row.pop()
 while rows and not rows[-1]:rows.pop()
 body,size,shown=[],0,0
 for row in rows[:ROWS]:
  body.append('<tr>'+''.join('<td>'+escape('' if x is None else str(x))+'</td>' for x in row)+'</tr>');size+=len(body[-1]);shown+=1
  if size>MOST:break
 cut=rest('%s rows'%format(shown,',')) if len(rows)>shown else ''
 return '<table>'+''.join(body)+'</table>'+cut+(rest('%d columns'%COLUMNS) if wide else '')
def preview(f):
 if f.suffix=='.pdf':return pdf(f)
 if f.suffix=='.docx':
  from docx import Document
  from docx.table import Table
  from docx.text.paragraph import Paragraph
  doc=Document(f);body=''
  parts=list(islice(doc.element.body.iterchildren(),ROWS+1))
  for node in parts[:ROWS]:
   if node.tag.endswith('}p'):
    p=Paragraph(node,doc);name=p.style.name if p.style is not None else ''
    tag='h2' if name.startswith(('Heading','Title')) else 'li' if name.startswith('List') else 'p'
    if p.text.strip():body+='<'+tag+'>'+escape(p.text)+'</'+tag+'>'
   elif node.tag.endswith('}tbl'):
    body+='<table>'+''.join('<tr>'+''.join('<td>'+escape(c.text)+'</td>' for c in r.cells)+'</tr>' for r in islice(Table(node,doc).rows,ROWS))+'</table>'
  if len(parts)>ROWS:body+=rest('part of the document')
 elif f.suffix=='.xlsx':body=sheet(f)
 else:
  from pptx import Presentation
  body=''.join('<section>'+'<br><br>'.join(escape(x.text) for x in s.shapes if x.has_text_frame)+'</section>' for s in Presentation(f).slides)
 return ('<meta charset=utf-8><style>body{font:16px/1.55 system-ui;padding:16px}table{border-collapse:collapse;margin:10px 0;width:100%}h2{font-size:18px;margin:18px 0 6px}td,section{padding:12px;border:1px solid #ccd;margin-bottom:12px;vertical-align:top}section{min-height:180px}p:first-child,tr:first-child{font-weight:bold;color:teal}</style>'+body).encode()
def pdf(f):
 import Quartz as Q,AppKit as A,base64
 doc=Q.PDFDocument.alloc().initWithURL_(A.NSURL.fileURLWithPath_(str(f.absolute())))
 pages=[]
 for i in range(min(doc.pageCount(),20)):
  img=doc.pageAtIndex_(i).thumbnailOfSize_forBox_((800,1140),0)
  rep=A.NSBitmapImageRep.imageRepWithData_(img.TIFFRepresentation())
  png=rep.representationUsingType_properties_(A.NSBitmapImageFileTypePNG,{})
  pages.append('<img style="width:100%" src="data:image/png;base64,'+base64.b64encode(bytes(png)).decode()+'">')
 return ('<meta charset=utf-8>'+''.join(pages)+(rest('20 pages') if doc.pageCount()>20 else '')).encode()
