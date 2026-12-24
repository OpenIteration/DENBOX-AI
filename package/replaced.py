"""Three pieces of Python packages in DENBOX AI's own version. The packages say of these pieces that they come from programs with other terms than the package itself (GIMP, iText, Ghostscript).
package/origins.py puts these in their place when the runtime is built, each with a note; the rest of the packages is as published. Each piece stands alone, because it is copied."""


def is_followed_by_binary_data(stream, length=10):
    """Say whether what comes after an `EI` cannot be page content, so that this `EI` belongs to the picture. By ISO 32000-1: a page goes on with an operator (Annex A), a number, a name, an array or a comment. pypdf has already read the first sign after the spaces."""
    import re
    here = stream.tell(); stream.seek(max(here - 1, 0)); ahead = stream.read(64).lstrip(b'\x00\t\n\x0c\r '); stream.seek(here)
    operator = rb"[bBf]\*?|B[DM]C|B[ITX]|cm?|CS|cs|d[01]?|D[oP]|E[ITX]|EMC|F|G|gs?|h|ID|i|[jJkKlmMnqQsSvwy]|MP|re|RG|rg|ri|SCN?|scn?|sh|T[*cdDfjJLmrswz]|W\*?|['\"]"
    page = rb'(?:(?:' + operator + rb'|[+-]?(?:\d+\.?\d*|\.\d+)|/[!-~]+)(?=[\x00\t\n\x0c\r ()<>\[\]/%]|$)|\[[\x00\t\n\x0c\r \d.+\-\]]|%)'
    return bool(ahead) and not re.match(page, ahead)


def readJPEGInfo(image):
    """Width, height, number of colours and density of an open JPEG file, by ITU-T T.81 and its JFIF header."""
    from reportlab.pdfbase.pdfdoc import PDFError
    data, at, dpi = image.read(), 0, (72, 72); two = lambda n: int.from_bytes(data[n:n + 2], 'big')
    while at + 16 <= len(data):
        code = data[at + 1]
        if data[at] != 0xFF or code == 0xFF: at += 1; continue                       # no marker here, or the filling before one
        if code in (0x00, 0x01) or 0xD0 <= code <= 0xD9: at += 2; continue           # these stand alone, without a length
        if code in (0xC0, 0xC1, 0xC2):
            if data[at + 4] != 8: raise PDFError('JPEG must have 8 bits per component')
            return two(at + 7), two(at + 5), data[at + 9], dpi
        if 0xC3 <= code <= 0xCF and code not in (0xC4, 0xCC): raise PDFError('JPEG Unsupported JPEG marker: %0.2x' % code)
        if code == 0xE0 and data[at + 4:at + 8] == b'JFIF': dpi = two(at + 12), two(at + 14)
        at += 2 + two(at + 2)
    raise PDFError('JPEG ends before it says how large its picture is')


class GimpGradientFile:
    """Pillow asks this class whether a file is a gradient of GIMP. DENBOX AI reads none, so the answer is no and Pillow goes on to the next kind of palette."""
    def __init__(self, fp): raise SyntaxError('GIMP gradients are not read in DENBOX AI')


# file in site-packages: (name of the piece, the whole file or only this function)
PLACES = {'pypdf/generic/_image_inline.py': ('is_followed_by_binary_data', False), 'reportlab/pdfbase/pdfutils.py': ('readJPEGInfo', False), 'PIL/GimpGradientFile.py': ('GimpGradientFile', True)}
