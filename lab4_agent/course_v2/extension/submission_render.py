"""Create editable, printable candidates. Use installed Office libraries and converters when available."""
import html
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def render(out, sections, slides):
    styles = """body{max-width:820px;margin:2em auto;padding:0 2em;font:17px/1.55 -apple-system,Arial,sans-serif;color:#172b37}h1,h2{line-height:1.15}h2{color:#174a57;margin-top:1.8em}p{max-width:76ch}section{break-inside:avoid}article{break-before:page;min-height:62vh;padding:2em 0;border-top:2px solid #156475}article p{font-size:1.2em}footer{color:#456;font-size:.9em}@media print{body{margin:0;max-width:none}article{min-height:0;break-before:page}article:first-of-type{break-before:auto}h2{break-after:avoid}}"""
    head = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>'+styles+'</style>'
    def content(items, tag):
        return "".join("<"+tag+"><h2>"+html.escape(title)+"</h2>"+"".join("<p>"+html.escape(p)+"</p>" for p in paras)+"</"+tag+">" for title,paras in items)
    title = "Lab Report 4: Iterative grounding and evidence checks"
    (out/"Lab_Report_4_Welch_Candidate.html").write_text(head+"<title>Lab Report 4</title><h1>"+title+"</h1>"+content(sections,"section")+"</html>", encoding="utf-8")
    (out/"Lab4_demo_slides_Candidate.html").write_text(head+"<title>Lab 4 demonstration</title>"+content(slides,"article")+"</html>",encoding="utf-8")
    (out/"Lab_Report_4_Welch_Candidate.md").write_text("# "+title+"\n\n"+"\n\n".join("## "+t+"\n\n"+"\n\n".join(paras) for t,paras in sections)+"\n",encoding="utf-8")
    versions = {}
    try:
        import docx
    except ImportError:
        versions["docx"] = "Unavailable. HTML and Markdown candidates are editable."
    else:
        doc = docx.Document()
        from docx.shared import Pt as WordPt, RGBColor as WordRGB
        from docx.oxml.ns import qn
        title_style=doc.styles["Title"]
        title_style.font.name="Arial"
        title_style.font.size=WordPt(23)
        title_style.font.color.rgb=WordRGB.from_string("152D37")
        pp=title_style.element.find(qn("w:pPr"))
        if pp is not None:
            for border in pp.findall(qn("w:pBdr")): pp.remove(border)
        doc.add_paragraph("Iterative grounding and evidence checks","Title")
        doc.add_paragraph("AM/ME/CE 295  |  Lab Report 4  |  Working candidate", "Subtitle")
        for t,paras in sections:
            doc.add_heading(t,1)
            for p in paras: doc.add_paragraph(p)
        doc.save(out/"Lab_Report_4_Welch_Candidate.docx")
        versions["docx"] = docx.__version__
    try:
        from pptx import Presentation
        import pptx
        from pptx.util import Inches, Pt
        from pptx.dml.color import RGBColor
    except ImportError:
        versions["pptx"] = "Unavailable. Open the HTML slides in a browser and print or present."
    else:
        deck = Presentation()
        deck.slide_width,deck.slide_height = Inches(13.33), Inches(7.5)
        for idx,(title, paras) in enumerate(slides,1):
            slide = deck.slides.add_slide(deck.slide_layouts[6])
            def line(x,y,w,h,txt,size,color,bold=False):
                shape = slide.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h))
                frame = shape.text_frame
                frame.word_wrap = True
                pr = frame.paragraphs[0]
                pr.text = txt
                pr.font.name = "Arial"
                pr.font.size = Pt(size)
                pr.font.bold = bold
                pr.font.color.rgb = RGBColor.from_string(color)
            line(.65,.4,12,.5,"AM/ME/CE 295     |     RESEARCH DEMONSTRATION",15,"245E66",True)
            line(.65,1.03,12,1.05,title,32,"152D37",True)
            for i,p in enumerate(paras):
                line(.7,2.23+1.3*i,11.8,1.27,p,20,"233B46")
            line(.7,6.92,11.5,.36,"LAB REPORT 4     /     WORKING CANDIDATE     /     "+str(idx),12,"46656C")
        deck.save(out/"Lab4_demo_slides_Candidate.pptx")
        versions["pptx"] = pptx.__version__
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    if not exe and Path("/Applications/LibreOffice.app/Contents/MacOS/soffice").is_file():
        exe = "/Applications/LibreOffice.app/Contents/MacOS/soffice"
    if exe:
        with tempfile.TemporaryDirectory() as td:
            profile = (Path(td)/"profile").as_uri()
            for name in ("Lab_Report_4_Welch_Candidate.docx","Lab4_demo_slides_Candidate.pptx"):
                path = out/name
                if path.is_file():
                    try:
                        c = subprocess.run([exe,"-env:UserInstallation="+profile,"--headless","--convert-to","pdf","--outdir",str(out),str(path)],
                                           capture_output=True,timeout=120)
                        versions[name+"_pdf"] = "generated" if c.returncode == 0 and path.with_suffix(".pdf").is_file() else "converter failed"
                    except (OSError,subprocess.TimeoutExpired):
                        versions[name+"_pdf"] = "converter unavailable"
    from printable import report_pdf, slides_pdf
    if not (out/"Lab_Report_4_Welch_Candidate.pdf").exists():
        report_pdf(out/"Lab_Report_4_Welch_Candidate.pdf",sections)
        versions["report_pdf"] = "Standard-library PDF text layout from the same measured sections."
    if not (out/"Lab4_demo_slides_Candidate.pdf").exists():
        slides_pdf(out/"Lab4_demo_slides_Candidate.pdf",slides)
        versions["slides_pdf"] = "Standard-library PDF slide layout from the same measured contents."
    return versions
