"""Build paper 6 submission files (Elsevier, numbered references).
usage: python build6.py OUTDIR"""
import re, sys, os
from docx import Document
from docx.shared import Pt, Inches, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import content7 as C

OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'; os.makedirs(OUT, exist_ok=True)
FIG = '../figures'
ORDER = []

def cite(t):
    def rep(m):
        keys = [k.strip().lstrip('@') for k in m.group(1).split(';')]
        nums = []
        for k in keys:
            assert k in C.REFS, k
            if k not in ORDER: ORDER.append(k)
            nums.append(ORDER.index(k) + 1)
        nums = sorted(set(nums)); parts = []; i = 0
        while i < len(nums):
            j = i
            while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1: j += 1
            parts.append(f'{nums[i]}–{nums[j]}' if j - i >= 2 else ','.join(map(str, nums[i:j + 1]))); i = j + 1
        return '[' + ','.join(parts) + ']'
    return re.sub(r'\[(@[^\]]+)\]', rep, t)

def base(doc, lines=True, double=True):
    st = doc.styles['Normal']; st.font.name = 'Times New Roman'; st.font.size = Pt(12)
    st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
    pf = st.paragraph_format; pf.line_spacing_rule = WD_LINE_SPACING.DOUBLE if double else WD_LINE_SPACING.SINGLE; pf.space_after = Pt(0 if double else 6)
    s = doc.sections[0]; s.page_width, s.page_height = Inches(8.5), Inches(11)
    for a in ('left_margin', 'right_margin', 'top_margin', 'bottom_margin'): setattr(s, a, Inches(1))
    if lines:
        ln = OxmlElement('w:lnNumType'); ln.set(qn('w:countBy'), '1'); ln.set(qn('w:restart'), 'continuous'); s._sectPr.insert(0, ln)
    p = s.footer.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER; r = p.add_run()
    for tag, txt in (('begin', None), (None, 'PAGE'), ('end', None)):
        if tag: e = OxmlElement('w:fldChar'); e.set(qn('w:fldCharType'), tag)
        else: e = OxmlElement('w:instrText'); e.set(qn('xml:space'), 'preserve'); e.text = txt
        r._r.append(e)

TOK = re.compile(r'(\*\*.+?\*\*|\*.+?\*|\^.+?\^|~.+?~)')
def runs(p, text, bold=False, italic=False, size=None):
    text = text.replace('\\*', '∗')
    for t in TOK.split(text):
        if not t: continue
        b, i, sup, sub = bold, italic, False, False
        if t.startswith('**'): t, b = t[2:-2], True
        elif t.startswith('*'): t, i = t[1:-1], True
        elif t.startswith('^'): t, sup = t[1:-1], True
        elif t.startswith('~'): t, sub = t[1:-1], True
        r = p.add_run(t); r.bold = b; r.italic = i; r.font.superscript = sup; r.font.subscript = sub
        if size: r.font.size = Pt(size)

def para(doc, text, bold=False, italic=False, align=None, indent=True, size=None, single=False):
    p = doc.add_paragraph()
    if align is not None: p.alignment = align
    if indent: p.paragraph_format.first_line_indent = Cm(1.0)
    if single: p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    runs(p, text, bold, italic, size); return p

def heading(doc, text, lvl=1):
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12); p.paragraph_format.keep_with_next = True
    r = p.add_run(text); r.bold = lvl == 1; r.italic = lvl == 2; return p

def table(doc, t):
    p = para(doc, cite(t['title']), indent=False, single=True); p.paragraph_format.space_before = Pt(12); p.paragraph_format.keep_with_next = True
    tb = doc.add_table(rows=1 + len(t['rows']), cols=len(t['headers'])); tb.style = 'Table Grid'; tb.alignment = WD_TABLE_ALIGNMENT.CENTER
    tot = sum(t['widths'])
    for i, row in enumerate([t['headers']] + t['rows']):
        for j, v in enumerate(row):
            c = tb.cell(i, j); c.width = Inches(6.5 * t['widths'][j] / tot)
            q = c.paragraphs[0]; q.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE; q.paragraph_format.first_line_indent = 0
            runs(q, cite(v), bold=(i == 0), size=9.5)
            if i < len(t['rows']): q.paragraph_format.keep_with_next = True
        trPr = tb.rows[i]._tr.get_or_add_trPr(); trPr.append(OxmlElement('w:cantSplit'))
    n = para(doc, cite(t['note']), indent=False, size=9.5, single=True); n.paragraph_format.space_after = Pt(12)

def figure(doc, f):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(f'{FIG}/{f["fig"]}.png', width=Inches(6.3 if f['fig'] == 'Figure_1' else (5.6 if f['fig'] == 'Figure_2' else 4.6)))
    c = para(doc, cite(f['cap']), indent=False, single=True, size=10.5); c.paragraph_format.space_after = Pt(12)

DECL = [('Declaration of competing interest', 'The author declares that he has no known competing financial interests or personal relationships that could have appeared to influence the work reported in this paper.'),
        ('Funding', 'This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.')]
AI = ('Declaration of generative AI and AI-assisted technologies in the manuscript preparation process',
      'During the preparation of this work the author used Claude (Anthropic) and ChatGPT (OpenAI) to write and check analysis code, check calculations and references, and edit the wording. After using these tools, the author reviewed and edited the content as needed and takes full responsibility for the content of the published article.')
CRED = ('CRediT authorship contribution statement', 'Bhavjeet Singh Hora: Conceptualization, Methodology, Software, Formal analysis, Investigation, Data curation, Validation, Visualization, Writing – original draft, Writing – review & editing.')

def manuscript(anon):
    ORDER.clear(); doc = Document(); base(doc)
    para(doc, C.TITLE, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, size=14)
    if not anon:
        para(doc, 'Bhavjeet Singh Hora', align=WD_ALIGN_PARAGRAPH.CENTER, indent=False)
        para(doc, 'College of Engineering and Computing, Florida International University, Miami, FL 33199, USA', italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent=False)
        para(doc, 'E-mail: bhavjeetsinghh@gmail.com · ORCID: 0009-0004-1991-0108', align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, size=11)
    heading(doc, 'Abstract'); para(doc, C.ABSTRACT, indent=False)
    q = para(doc, '', indent=False); runs(q, '**Keywords:** ' + '; '.join(C.KEYWORDS))
    for h, body in C.SECTIONS:
        heading(doc, h)
        for b in body:
            if isinstance(b, str): para(doc, cite(b))
            elif 'h2' in b: heading(doc, b['h2'], 2)
            elif 'table' in b: table(doc, C.TABLES[b['table']])
            elif 'fig' in b: figure(doc, b)
            elif 'eq' in b:
                e = doc.add_paragraph(); e.alignment = WD_ALIGN_PARAGRAPH.CENTER; runs(e, b['eq'] + f'  ({b["n"]})')
    heading(doc, 'Data availability'); para(doc, cite(C.DATA_STATEMENT_ANON if anon else C.DATA_STATEMENT), indent=False)
    if not anon:
        for h, t in [CRED] + DECL: heading(doc, h); para(doc, t, indent=False)
    heading(doc, AI[0]); para(doc, AI[1] if not anon else AI[1].replace('the author used', 'the author(s) used').replace('the author reviewed', 'the author(s) reviewed').replace('takes full', 'take full'), indent=False)
    heading(doc, 'References')
    for i, k in enumerate(ORDER, 1):
        r = para(doc, f'[{i}] {C.REFS[k]}', indent=False); r.paragraph_format.left_indent = Cm(0.9); r.paragraph_format.first_line_indent = Cm(-0.9)
    assert set(ORDER) == set(C.REFS), set(C.REFS) - set(ORDER)
    return doc

manuscript(True).save(f'{OUT}/Manuscript_anonymized.docx')
manuscript(False).save(f'{OUT}/Manuscript_with_author_details.docx')

# title page
d = Document(); base(d, lines=False)
para(d, C.TITLE, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, size=14)
para(d, 'Bhavjeet Singh Hora', align=WD_ALIGN_PARAGRAPH.CENTER, indent=False)
para(d, 'College of Engineering and Computing, Florida International University, Miami, FL 33199, USA', italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent=False)
heading(d, 'Corresponding author')
para(d, 'Bhavjeet Singh Hora, College of Engineering and Computing, Florida International University, 11200 SW 8th Street, Miami, FL 33199, USA. Phone: +1 786 942 9575. E-mail: bhavjeetsinghh@gmail.com. ORCID: https://orcid.org/0009-0004-1991-0108', indent=False)
ORDER.clear()
for h, t in [('Data availability', cite(C.DATA_STATEMENT).replace('[1]', '(Tao et al., 2025)')), CRED] + DECL + [AI, ('Acknowledgements', 'None.')]:
    heading(d, h); para(d, t, indent=False)
d.save(f'{OUT}/Title_page.docx')

# highlights
h = Document(); base(h, lines=False, double=False); heading(h, 'Highlights')
for x in C.HIGHLIGHTS:
    assert len(x) <= 85, (len(x), x)
    p = h.add_paragraph(style='List Bullet'); p.add_run(x)
h.save(f'{OUT}/Highlights.docx')

# declaration of competing interest
k = Document(); base(k, lines=False, double=False); heading(k, 'Declaration of competing interest')
para(k, '☒ The author declares that he has no known competing financial interests or personal relationships that could have appeared to influence the work reported in this paper.', indent=False)
para(k, f'Manuscript: "{C.TITLE}"', indent=False); para(k, 'Bhavjeet Singh Hora, 2 December 2026', indent=False)
k.save(f'{OUT}/Declaration_of_competing_interest.docx')
print('refs', len(ORDER), 'abstract words', len(C.ABSTRACT.split()), 'highlights', [len(x) for x in C.HIGHLIGHTS])
