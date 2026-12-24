"""Makes the invented one-page PDF of the document tests. Usage: make_tram_fixture.py FILE"""
import sys
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
s = getSampleStyleSheet()
SimpleDocTemplate(sys.argv[1], title='Harbor line 31 (fictional)', invariant=1).build(
    [Paragraph('FICTIONAL TEST DOCUMENT. This tram line does not exist.', s['Italic']), Spacer(1, 12), Paragraph('Harbor line 31', s['Heading2']),
     Paragraph('The tram of line 31 is painted green. It leaves the lighthouse stop every twelve minutes.', s['BodyText'])])
