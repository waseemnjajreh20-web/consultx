"""Build private page-level evidence from authorized PDFs; no network.
Supports full SBC 201/401/501/801 files, legacy split files, and the 2022
education guide. Does not OCR, interpret tables, or assert code compliance.
"""
import argparse, hashlib, json, re
from pathlib import Path
CODES=("201","401","501","801","EDU")
EDU_TOPICS=[
 (1,1,"Cover / الغلاف"),(2,2,"Front matter / افتتاحية"),(3,3,"Contents / فهرس المحتويات"),
 (4,4,"Introduction / المقدمة"),(5,5,"General provisions / الأحكام العامة"),
 (6,7,"Definitions and educational occupancy / مصطلحات وتعريفات وإشغال التعليم"),
 (8,10,"Licensing process / رحلة المستثمر وإجراءات الترخيص"),
 (11,13,"External inspection / الكشف الخارجي ووصول الدفاع المدني"),
 (14,20,"Means of egress / سبل الهروب والمخارج والإخلاء"),
 (21,28,"Fire protection systems / أنظمة الحماية من الحريق والرش والإنذار"),
 (29,33,"Storage and housekeeping / التخزين والنظافة العامة"),
 (34,39,"Electrical safety / السلامة الكهربائية"),
 (40,43,"Hazardous materials / المواد الخطرة"),(44,44,"References / المراجع")]
def digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()
def family(p):
    m=re.match(r"SBC\s+(201|401|501|801)\b",p.name,re.I)
    if m: return m[1]
    if "مباني التعليم" in p.name or "education-guide" in p.name.lower(): return "EDU"
def page_label(code,txt):
    if code=="EDU": return None
    m=re.search(r'(?im)SBC\s*'+code+r'\s*-\s*(?:CC|CR)\s*-\s*(?:2024|24)\s*\n[ \t]*([0-9]+|[ivxlcdm]+)[ \t]*(?:\n|$)',txt[:600])
    if not m: return None
    s=m[1]; return int(s) if s.isdigit() else s.lower()
def page_kind(txt):
    h=" ".join(txt[:180].upper().split())
    if "TABLE OF CONTENTS" in h or "SUMMARY OF CHAPTERS" in h: return "CONTENTS"
    if h.startswith("INDEX") or h.startswith("SUBJECT INDEX"): return "INDEX"
    if "REFERENCED STANDARDS" in h: return "REFERENCED_STANDARDS"
    if "BIBLIOGRAPHY" in h: return "BIBLIOGRAPHY"
    return "BODY_OR_FRONT_MATTER"
def build(input_dir,output_dir):
    import fitz
    output_dir=Path(output_dir); output_dir.mkdir(parents=True,exist_ok=True)
    grouped={c:[] for c in CODES}; audit=[]
    for p in sorted(Path(input_dir).glob("*.pdf")):
        c=family(p)
        if c: grouped[c].append(p)
    for c,files in grouped.items():
        if not files: continue
        full=[]; splits=[]
        for p in files:
            m=re.search(r"-(\d+)-(\d+)\.pdf$",p.name)
            if m and c!="EDU": splits.append((int(m[1]),int(m[2]),p))
            else: full.append(p)
        if len(full)>1: raise ValueError("Ambiguous full sources for "+c)
        selections=[(1,None,full[0])] if full else sorted(splits)
        last=0
        target=output_dir/f"{'EDU' if c=='EDU' else 'SBC'+c}.jsonl"
        with target.open("w",encoding="utf8") as w:
            for start,end,p in selections:
                with fitz.open(p) as doc:
                    if start<=last or (end is not None and len(doc)!=end-start+1):
                        raise ValueError("Unexpected or overlapping range: "+p.name)
                    last=start+len(doc)-1
                    counts={"page_count":len(doc),"nonempty_text_pages":0,"numeric_printed_pages":0,
                            "roman_printed_pages":0,"image_review_pages":0,"short_text_pages":0}
                    form="GUIDANCE" if c=="EDU" else ("CR" if c=="401" else "CC")
                    edition="2022" if c=="EDU" else "2024"
                    for i,page in enumerate(doc):
                        txt=page.get_text()
                        # Do not remove copyright notices or modify original content.
                        # Keep short and empty pages for coverage and visual review.
                        label=page_label(c,txt)
                        kind=page_kind(txt)
                        count=len(re.sub(r"\s+","",txt))
                        if count: counts["nonempty_text_pages"]+=1
                        if count<100: counts["short_text_pages"]+=1
                        if isinstance(label,int): counts["numeric_printed_pages"]+=1
                        elif label: counts["roman_printed_pages"]+=1
                        quality="NATIVE_TEXT_UNVERIFIED"
                        if c=="EDU":
                            quality="IMAGE_REVIEW_REQUIRED"
                            kind="GUIDANCE"
                            label=i if i>0 else None # visually verified TOC and displayed numbering
                        elif count<100: quality="IMAGE_OR_SPARSE_TEXT_REVIEW_REQUIRED"
                        if "REVIEW_REQUIRED" in quality: counts["image_review_pages"]+=1
                        row=dict(code=c,edition=edition,document_type=form,source_file=p.name,
                                 file_page=i+1,original_pdf_page=start+i,printed_page=label,
                                 printed_page_basis=("GUIDE_VISIBLE_NUMBERING_PATTERN" if c=="EDU" and label else
                                    "EXTRACTED_HEADER" if label is not None else "UNKNOWN"),
                                 page_kind=kind,text_quality=quality,text=txt)
                        if c=="EDU":
                            row["topic_hint"]=next(t for a,b,t in EDU_TOPICS if a<=i+1<=b)
                        w.write(json.dumps(row,ensure_ascii=False)+"\n")
                    audit.append(dict(code=c,edition=edition,document_type=form,file=p.name,sha256=digest(p),
                                      start=start,end=last,**counts))
    return audit
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input_dir",type=Path);p.add_argument("output_dir",type=Path)
    p.add_argument("--audit",type=Path)
    a=p.parse_args(); result=build(a.input_dir,a.output_dir)
    if a.audit: a.audit.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    else: print(json.dumps(result,ensure_ascii=False,indent=2))
