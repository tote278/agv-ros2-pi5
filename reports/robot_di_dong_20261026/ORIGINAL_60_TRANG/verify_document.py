"""Validate deliverable structure, evidence integrity and recomputed numbers.
Does not claim a Word rendering/pagination check and never contacts ROS.
"""
from pathlib import Path
import json,zipfile,hashlib,math,re,io
from docx import Document
from PIL import Image
from lxml import etree
R=Path(__file__).parent
p=R/'BAO_CAO_ROBOT_DI_DONG_TOTET.docx';d=Document(p)
sources=json.loads((R/'sources.json').read_text());errors=[]
for k,m in sources.items():
 if hashlib.sha256(Path(m['path']).read_bytes()).hexdigest()!=m['sha256']:errors.append('source drift '+k)
with zipfile.ZipFile(p) as z:
 assert z.testzip() is None
 tree=etree.fromstring(z.read('word/document.xml'));ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main','m':'http://schemas.openxmlformats.org/officeDocument/2006/math','a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
 maths=tree.xpath('//m:oMath',namespaces=ns);assert len(maths)==30
 media=[n for n in z.namelist() if n.startswith('word/media/')]
 for n in media:
  with Image.open(io.BytesIO(z.read(n))) as im:im.verify()
 assert len(media)==10
 assert len(tree.xpath('//a:blip',namespaces=ns))==10
 texts=tree.xpath('//w:t/text()',namespaces=ns);alltext=' '.join(texts)
 for required in ['Trần Công Bách','Võ Thiện Nhân','Nguyễn Thị Thùy Tiên','Phạm Quốc Phương','23DRTA1','CHƯƠNG 6','747,8','749,2','28,086','UNKNOWN']:
  assert required in alltext,required
 assert d.styles['Normal'].font.name=='Times New Roman' and d.styles['Normal'].font.size.pt==13
 assert d.styles['Normal'].paragraph_format.line_spacing==1.5
 assert abs(d.sections[0].page_width.cm-21)<.01 and abs(d.sections[0].page_height.cm-29.7)<.01
 assert len(d.tables)==18
for f in (R/'SO_DO_HE_THONG').glob('*.svg'):etree.parse(str(f))
assert math.isclose(60*.1/(2*math.pi*.034),28.08616642798153,rel_tol=1e-12)
assert 11*35.5*2==781
assert math.isclose(2*math.pi*.034/747.8*1000,.28567571602581704,rel_tol=1e-12)
assert not errors,errors
report={'result':'PASS_STRUCTURAL_AND_EVIDENCE','source_files_verified':len(sources),'tables':18,'numbered_equations':30,'embedded_images_decoded':10,'svg_diagrams_parsed':len(list((R/'SO_DO_HE_THONG').glob('*.svg'))),'docx_crc_and_reopen':True,'a4_TNR13_spacing1_5':True,'math_recomputed':True,'rendered_page_count':'NOT VERIFIED','renderer':'No Word/LibreOffice or connected Word session; GUI open/pagination not certified'}
(R/'VERIFICATION_FINAL.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))
