"""Small PDF text renderer for Mac Python's standard library, with explicit page and line fitting."""
import textwrap
from pathlib import Path


def safe_text(s):
    s = s.translate(str.maketrans({"→":" to ","≥":">=","≤":"<=","−":"-","–":"-","—":" - ","×":" x "}))
    return s.encode("cp1252","replace").decode("latin1").replace("\\","\\\\").replace("(","\\(").replace(")","\\)")


def text_at(x,y,size,text,bold=False,muted=False):
    return "BT /%s %s Tf %s rg %.2f %.2f Td (%s) Tj ET\n" % (
        "F2" if bold else "F1",size,"0.16 0.34 0.36" if muted else "0.09 0.17 0.20",x,y,safe_text(text))


def write_pdf(path,width,height,pages):
    # Standard Base-14 fonts and uncompressed page streams make receipts simple to inspect.
    objects = [b"",b"",b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
    kids=[]
    for stream in pages:
        data=stream.encode("latin1")
        page_id,stream_id=len(objects)+1,len(objects)+2
        kids.append(str(page_id)+" 0 R")
        objects.append(("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents %d 0 R >>" % (width,height,stream_id)).encode())
        objects.append(("<< /Length %d >>\nstream\n"%len(data)).encode()+data+b"endstream")
    objects[0]=b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[1]=("<< /Type /Pages /Count %d /Kids [%s] >>"%(len(kids)," ".join(kids))).encode()
    output=bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets=[]
    for i,obj in enumerate(objects,1):
        offsets.append(len(output))
        output.extend(("%d 0 obj\n"%i).encode()+obj+b"\nendobj\n")
    xref=len(output)
    output.extend(("xref\n0 %d\n0000000000 65535 f \n"%(len(objects)+1)).encode())
    for off in offsets: output.extend(("%010d 00000 n \n"%off).encode())
    output.extend(("trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"%(len(objects)+1,xref)).encode())
    path.write_bytes(output)


def report_pdf(path,sections):
    pages=[]
    lines=[]
    y=0
    def flush():
        if lines:
            pages.append("".join(lines)+text_at(48,30,9,"AM/ME/CE 295   |   WORKING CANDIDATE   |   "+str(len(pages)+1),muted=True))
            lines.clear()
    def header(first):
        nonlocal y
        lines.append(text_at(48,741,11,"AM/ME/CE 295     /     LAB REPORT 4",True,True))
        if first:
            lines.append(text_at(48,697,25,"Iterative grounding and evidence checks",True))
            y=656
        else:
            y=706
    header(True)
    for title,paras in sections:
        if y<133: flush();header(False)
        lines.append(text_at(48,y,16,title,True,True));y-=25
        for paragraph in paras:
            for line in textwrap.wrap(paragraph,width=87,break_long_words=True):
                if y<64: flush();header(False)
                lines.append(text_at(48,y,10.5,line));y-=15
            y-=6
        y-=12
    flush()
    write_pdf(path,612,792,pages)


def slides_pdf(path,slides):
    pages=[]
    for t,paras in slides:
        body=[]
        for p in paras:
            body.extend(textwrap.wrap(p,width=74,break_long_words=True))
            body.append("")
        # Split a long slide instead of compressing content until it becomes illegible.
        while body:
            chunk,body=body[:15],body[15:]
            lines=[text_at(48,489,13,"AM/ME/CE 295     /     RESEARCH DEMONSTRATION",True,True),
                   text_at(48,435,28,t,True)]
            for i,s in enumerate(chunk):
                lines.append(text_at(48,385-i*20,16,s))
            lines.append(text_at(48,30,10,"LAB REPORT 4    /    WORKING CANDIDATE    /    "+str(len(pages)+1),muted=True))
            pages.append("".join(lines))
    write_pdf(path,960,540,pages)
