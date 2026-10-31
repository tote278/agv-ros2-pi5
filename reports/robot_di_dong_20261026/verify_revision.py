from pathlib import Path
import json,zipfile,re,hashlib,io,runpy,unicodedata
from lxml import etree
from docx import Document
from PIL import Image,ImageOps,ImageDraw
import pymupdf as fitz
r=Path(__file__).resolve().parent;file=r/'BAO_CAO_ROBOT_DI_DONG_TOTET_DA_SUA.docx'
ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main','m':'http://schemas.openxmlformats.org/officeDocument/2006/math'}
with zipfile.ZipFile(file) as z:
 assert z.testzip() is None
 root=etree.fromstring(z.read('word/document.xml'));styles=etree.fromstring(z.read('word/styles.xml'))
 formula_paras=root.xpath('//w:p[m:oMath]',namespaces=ns);assert len(formula_paras)==30
 ids=[];formula_details={}
 for p in formula_paras:
  tx=''.join(p.xpath('.//w:t/text()',namespaces=ns));match=re.search(r'\((\d+\.\d+)\)\s*$',tx);assert match,tx
  number=match.group(1);ids.append(number)
  formula_details[number]={'fractions':len(p.xpath('.//m:f',namespaces=ns)),'subscripts':len(p.xpath('.//m:sSub',namespaces=ns)),'equation_array':len(p.xpath('.//m:eqArr',namespaces=ns))}
 expected=[f'2.{i}' for i in range(1,25)]+['3.1','4.1','4.2','4.3','5.1','5.2'];assert ids==expected
 assert formula_details['2.16']['subscripts']>=8
 assert formula_details['2.17']['fractions']==3
 assert formula_details['2.19']['subscripts']>=4 and formula_details['2.19']['equation_array']==1
 for p in formula_paras:
  assert not re.search('[₀-₉ₖₗₘₙ₊₋]', ''.join(p.xpath('.//m:t/text()',namespaces=ns)))
 entries=[];fields=[]
 for instr in root.xpath('//w:instrText',namespaces=ns):
  if 'TOC' not in (instr.text or ''):continue
  parent=instr.getparent()
  while parent is not None and parent.tag!='{'+ns['w']+'}sdtContent':parent=parent.getparent()
  assert parent is not None
  rows=[]
  for p in parent.xpath('./w:p',namespaces=ns):
   texts=p.xpath('.//w:t/text()',namespaces=ns)
   if texts and re.fullmatch(r'\d+',texts[-1]):rows.append({'title':''.join(texts[:-1]).strip(),'page':int(texts[-1])})
  fields.append({'instruction':instr.text,'entries':rows});entries+=rows
 assert len(fields)==3 and [len(f['entries']) for f in fields]==[36,11,18]
 for name in [n for n in z.namelist() if n.startswith('word/media/')]:
  try:Image.open(io.BytesIO(z.read(name))).verify()
  except Exception as ex:raise AssertionError(name) from ex
 xmltext=' '.join(root.xpath('//w:t/text()',namespaces=ns));assert 'Nguyễn Thị Thủy Tiên' in xmltext and 'Nguyễn Thị Thùy Tiên' not in xmltext
 for m in json.loads((r/'roster_verified.json').read_text())['members']:assert m['name'] in xmltext and m['student_id'] in xmltext
 explicit=len(root.xpath('//w:br[@w:type="page"]',namespaces=ns));assert explicit<=12
# Original high-value content is unchanged; only one sourced photo block added.
old=runpy.run_path(str(r/'ORIGINAL_60_TRANG/content.py'))['PAGES'];new=runpy.run_path(str(r/'content.py'))['PAGES']
assert len(old)==len(new)==33
for (a,blocks),(b,now) in zip(old,new):
 assert a==b
 for block in blocks:assert block in now,('lost content',a,block)
# Map file references and production files are read-only; validate original source digests.
sources=json.loads((r/'sources.json').read_text())
for key,m in sources.items():assert hashlib.sha256(Path(m['path']).read_bytes()).hexdigest()==m['sha256'],key
# Match index caches against actual exported outline pages.
meta=json.loads((r/'RENDER_VERIFICATION.json').read_text())
norm=lambda x:re.sub(r'\s+','',unicodedata.normalize('NFC',x))
head={norm(x['text']):x['page'] for x in meta['headings']}
for row in fields[0]['entries']:assert head.get(norm(row['title']))==row['page'],row
pdf=fitz.open(r/'BAO_CAO_ROBOT_DI_DONG_TOTET_DA_SUA.pdf');assert len(pdf)==meta['page_count']
# Check every figure/table list page number against caption text in the PDF.
caption_checks=[]
for field in fields[1:]:
 for row in field['entries']:
  text=norm(row['title']);candidates=[]
  for page_index,page in enumerate(pdf):
   if page_index+1 in [4,5]:continue
   if text in norm(page.get_text()):candidates.append(page_index+1)
  assert row['page'] in candidates,('caption page mismatch',row,candidates)
  caption_checks.append({'title':row['title'],'cached_page':row['page'],'actual_page_match':True})
pages=[];overflow=[];math_crops=[]
for i,page in enumerate(pdf):
 tx=page.get_text();lines=[s for s in tx.splitlines() if s.strip() and not s.startswith('HUTECH') and not re.match(r'^Trang\s*\d+$',s)]
 chars=sum(map(len,lines));assert chars>0,('blank page',i+1)
 if i>0:assert chars>200,('nearly empty page',i+1)
 pages.append({'page':i+1,'body_chars':chars,'first':lines[0] if lines else ''})
 for block in page.get_text('dict')['blocks']:
  for line in block.get('lines',[]):
   for span in line['spans']:
    if span['bbox'][0]<45 or span['bbox'][2]>page.rect.width-40:overflow.append({'page':i+1,'text':span['text'],'bbox':span['bbox']})
 # Save each rendered page for reproducible visual inspection, no remote service.
 pimg=page.get_pixmap(matrix=fitz.Matrix(.6,.6));pimg.save(r/'render_revision'/f'page_{i+1:02}.png')
 for number in ids:
  matches=page.search_for('('+number+')')
  for rect in matches:
   if rect.x0<300:continue
   clip=fitz.Rect(70,max(60,rect.y0-65),550,min(page.rect.height-55,rect.y1+45))
   path=r/'render_revision'/('eq_'+number.replace('.','_')+'.png');page.get_pixmap(matrix=fitz.Matrix(1.7,1.7),clip=clip).save(path)
   math_crops.append(number);break
assert set(math_crops)==set(ids),(set(ids)-set(math_crops))
# Overview sheets, all pages are visible for review.
for group in range(0,len(pdf),12):
 canvas=Image.new('RGB',(1000,4*375),'#dddddd');draw=ImageDraw.Draw(canvas)
 for j,i in enumerate(range(group,min(group+12,len(pdf)))):
  im=Image.open(r/'render_revision'/f'page_{i+1:02}.png').convert('RGB');im.thumbnail((320,345));x=(j%3)*333+(333-im.width)//2;y=(j//3)*375+23;canvas.paste(im,(x,y));draw.text(((j%3)*333+12,(j//3)*375+5),str(i+1),fill='black')
 canvas.save(r/'render_revision'/f'overview_{group+1:02}.jpg')
report={'result':'PASS_STRUCTURAL_RENDER_AND_EVIDENCE','renderer':meta['renderer'],'original_rendered_pages':60,'revised_rendered_pages':len(pdf),'blank_pages':[],'nearly_empty_pages':[],'page_inventory':pages,'equations':formula_details,'all30_equations_rendered':len(set(math_crops))==30,'indexes':fields,'toc_actual_outline_pages_match':True,'all29_caption_index_pages_match':True,'caption_index_checks':caption_checks,'source_files_verified':len(sources),'original_technical_blocks_preserved':True,'explicit_hard_page_breaks':explicit,'requested_body_font':'Times New Roman13 /1.5','render_font_caveat':meta['font_limitation'],'possible_horizontal_overflow':overflow}
(r/'VERIFICATION_REVISION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps({k:v for k,v in report.items() if k not in ['page_inventory','equations','indexes','caption_index_checks']},ensure_ascii=False,indent=2))
