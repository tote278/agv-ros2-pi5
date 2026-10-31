"""Run with private LibreOffice UNO Python paths; only this report is opened."""
import sys,time,json
from pathlib import Path
import uno
from com.sun.star.beans import PropertyValue
r=Path(__file__).resolve().parent
local=uno.getComponentContext();resolver=local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver',local)
for i in range(50):
 try:ctx=resolver.resolve('uno:pipe,name=totet_document_review;urp;StarOffice.ComponentContext');break
 except Exception:time.sleep(.2)
else:raise RuntimeError('private LibreOffice pipe not available')
def prop(name,value):p=PropertyValue();p.Name=name;p.Value=value;return p
desktop=ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop',ctx)
source=r/'BAO_CAO_ROBOT_DI_DONG_TOTET_DA_SUA.docx'
doc=desktop.loadComponentFromURL(uno.systemPathToFileUrl(str(source)),'_blank',0,(prop('Hidden',True),prop('ReadOnly',False),prop('UpdateDocMode',3),prop('MacroExecutionMode',4)))
if doc is None:raise RuntimeError('failed to open DOCX')
# Compact index styles only; preserve the required body font/1.5 spacing.
styles=doc.StyleFamilies.getByName('ParagraphStyles')
index_styles=[]
for name in styles.getElementNames():
 if name in ['Contents 1','Contents 2','User Index 1','User Index 2']:
  st=styles.getByName(name);st.CharFontName='Times New Roman';st.CharHeight=12
  st.ParaTopMargin=0;st.ParaBottomMargin=35
  spacing=uno.createUnoStruct('com.sun.star.style.LineSpacing');spacing.Mode=0;spacing.Height=105;st.ParaLineSpacing=spacing
  index_styles.append(name)
indexes=doc.getDocumentIndexes();print('indexes',indexes.Count,'styles',index_styles,flush=True)
for _ in range(3):
 doc.refresh();doc.getTextFields().refresh()
 for i in range(indexes.Count):indexes.getByIndex(i).update()
 view=doc.CurrentController.ViewCursor;view.jumpToLastPage()
# A fresh outline page map for validation, without fabricating physical metrics.
headings=[];enum=doc.Text.createEnumeration()
while enum.hasMoreElements():
 el=enum.nextElement()
 if el.supportsService('com.sun.star.text.Paragraph') and el.ParaStyleName.startswith('Heading'):
  view.gotoRange(el.Start,False);headings.append({'text':el.String,'page':view.Page,'style':el.ParaStyleName})
view.jumpToLastPage();pages=view.Page
# Store index caches and PDF from the same live layout.
if '--pdf-only' not in sys.argv:
 doc.storeAsURL(uno.systemPathToFileUrl(str(source)),(prop('FilterName','Office Open XML Text'),prop('Overwrite',True)))
pdf=r/'BAO_CAO_ROBOT_DI_DONG_TOTET_DA_SUA.pdf'
doc.storeToURL(uno.systemPathToFileUrl(str(pdf)),(prop('FilterName','writer_pdf_Export'),prop('Overwrite',True)))
metadata={'renderer':'LibreOffice24.2.7.2 private extracted Debian packages','page_count':pages,'indexes_updated':indexes.Count,'headings':headings,'font_limitation':'DOCX requests Times New Roman/Cambria Math; local render uses Liberation Serif and private TeX Gyre Termes Math fallback. Word with original fonts can repaginate.','docx':str(source),'pdf':str(pdf)}
(r/'RENDER_VERIFICATION.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2));print('saved pages',pages,flush=True)
doc.close(True);desktop.terminate()
