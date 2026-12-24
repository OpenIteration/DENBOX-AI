from html import escape
from itertools import islice
ROWS=1000   # a preview: more of it would keep the window waiting
rest=lambda what:'<p><b>This preview shows the first %s. Save a copy to see all of it.</b></p>'%what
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
 elif f.suffix=='.xlsx':
  from openpyxl import load_workbook
  book=load_workbook(f,read_only=True);rows=list(islice(book.active.values,ROWS+1));book.close()
  body='<table>'+''.join('<tr>'+''.join('<td>'+escape('' if x is None else str(x))+'</td>' for x in row)+'</tr>' for row in rows[:ROWS])+'</table>'+(rest('1,000 rows') if len(rows)>ROWS else '')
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
