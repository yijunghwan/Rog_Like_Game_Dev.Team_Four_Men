"""Read cell values from an .xlsx without styles (works for files saved by Hancell / other tools that openpyxl rejects).
read_xlsx(path) -> {sheet_name: {(row, col): value}}  (row/col 1-based; numbers as float, text as str; formulas -> cached value)
"""
import re
import zipfile
import xml.etree.ElementTree as ET

NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
      'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
      'rel': 'http://schemas.openxmlformats.org/package/2006/relationships'}


def _col(ref):
    letters = re.match(r'[A-Z]+', ref).group(0)
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n, int(ref[len(letters):])


def read_xlsx(path):
    z = zipfile.ZipFile(path)
    shared = []
    if 'xl/sharedStrings.xml' in z.namelist():
        for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si', NS):
            shared.append(''.join(t.text or '' for t in si.iter('{%s}t' % NS['m'])))
    rels = {r.get('Id'): r.get('Target') for r in ET.fromstring(z.read('xl/_rels/workbook.xml.rels')).findall('rel:Relationship', NS)}
    out = {}
    for sh in ET.fromstring(z.read('xl/workbook.xml')).find('m:sheets', NS).findall('m:sheet', NS):
        target = rels[sh.get('{%s}id' % NS['r'])].lstrip('/')
        target = target if target.startswith('xl/') else 'xl/' + target
        cells = {}
        for c in ET.fromstring(z.read(target)).iter('{%s}c' % NS['m']):
            col, row = _col(c.get('r'))
            t = c.get('t')
            v = c.find('m:v', NS)
            if t == 's' and v is not None:
                val = shared[int(v.text)]
            elif t == 'inlineStr':
                val = ''.join(x.text or '' for x in c.iter('{%s}t' % NS['m']))
            elif t == 'str':
                val = v.text if v is not None else None
            elif v is not None and v.text is not None:
                try:
                    val = float(v.text)
                except ValueError:
                    val = v.text
            else:
                val = None
            cells[(row, col)] = val
        out[sh.get('name')] = cells
    return out


def rows(cells, first_row=2, ncols=20):
    last = max((r for r, _ in cells), default=0)
    for r in range(first_row, last + 1):
        yield r, [cells.get((r, c)) for c in range(1, ncols + 1)]
