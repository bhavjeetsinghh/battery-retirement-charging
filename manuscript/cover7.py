from docx import Document
from docx.shared import Pt
import content7 as C
c = Document(); st = c.styles['Normal']; st.font.name = 'Times New Roman'; st.font.size = Pt(12); st.paragraph_format.space_after = Pt(8)
L = ['2 December 2026', 'The Editor-in-Chief\nJournal of Energy Storage', 'Dear Editor,',
 f'I am pleased to submit the manuscript "{C.TITLE}" for consideration as a research article in the Journal of Energy Storage.',
 'Batteries are retired at 80% of nominal capacity, but capacity is rarely measured in service, whereas the charging response is recorded every cycle. Using the public TBSI-Sunwoda dataset (32 NCM811 cells under multi-step fast charging at 25–55 °C) and a protocol fixed before any analysis, the manuscript compares retirement decided from measured capacity, from a label-free indicator built on charging features, and from learned remaining-useful-life models, costed with a renewal-reward model. Within the temperatures covered by training cells, a conservative quantile model on charging features matched capacity-based retirement (99.0% versus 99.5% of the achievable saving, with no cell passing end of life). The label-free indicator was unusable, because it reacted to a protocol change and its level at end of life depended on temperature. At an unseen cooler temperature, every learned policy, including one with conformal risk control, let all cells pass end of life.',
 'The results give practical guidance on when charging data can replace capacity tests for retirement and second-life decisions, and where they cannot. I believe the work fits the journal\'s scope in battery ageing, state-of-health management and the operation of energy storage systems.',
 'Related work. The decision framework follows the author\'s companion manuscripts on turbofan engines, under review at Engineering Applications of Artificial Intelligence (EAAI-26-40163) and Reliability Engineering & System Safety (JRESS-D-26-10018), which are cited. The present manuscript uses a different asset, dataset and question and does not repeat their analyses.',
 'This manuscript is original, has not been published, and is not under consideration elsewhere. All data are public, and the protocol, code and results are openly available (link on the title page). There are no competing interests and no funding. The use of AI tools is declared in the manuscript.',
 'Thank you for considering this submission.',
 'Sincerely,\nBhavjeet Singh Hora\nCollege of Engineering and Computing, Florida International University, 11200 SW 8th Street, Miami, FL 33199, USA\nbhavjeetsinghh@gmail.com | +1 786 942 9575 | ORCID 0009-0004-1991-0108']
for t in L:
    p = c.add_paragraph()
    for i, line in enumerate(t.split('\n')):
        if i: p.add_run().add_break()
        p.add_run(line)
c.save('out/Cover_letter.docx')
