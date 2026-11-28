"""Build private page-level evidence from authorized PDFs; no network.
Supports full SBC 201/401/501/801 files, legacy split files, and the 2022
education guide. Does not OCR, interpret tables, or assert code compliance.
"""
import argparse, hashlib, json, re, shutil, subprocess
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
def text_digest(text):
    return hashlib.sha256(text.encode("utf8")).hexdigest()

def source_edition(path, code):
    stem=re.sub(r"-\d+-\d+$", "", path.stem)
    years=set(re.findall(r"(?<!\d)((?:19|20)\d{2})(?!\d)", stem))
    if len(years)>1: raise ValueError("Ambiguous edition: "+path.name)
    if years: return next(iter(years))
    if code=="EDU": return "2022"
    raise ValueError("Explicit source edition required in filename: "+path.name)

def page_label(code,txt,edition="2024"):
    if code=="EDU": return None
    m=re.search(r'(?im)SBC\s*'+code+r'\s*-\s*(?:CC|CR)\s*-\s*(?:'+re.escape(edition)+'|'+re.escape(edition[-2:])+r')\s*\n[ \t]*([0-9]+|[ivxlcdm]+)[ \t]*(?:\n|$)',txt[:600])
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
    grouped={}; audit=[]
    for p in sorted(Path(input_dir).glob("*.pdf")):
        c=family(p)
        if c: grouped.setdefault((c,source_edition(p,c)),[]).append(p)
    for (c,edition),files in sorted(grouped.items()):
        full=[]; splits=[]
        for p in files:
            m=re.search(r"-(\d+)-(\d+)\.pdf$",p.name)
            if m and c!="EDU": splits.append((int(m[1]),int(m[2]),p))
            else: full.append(p)
        if len(full)>1 or full and splits:
            raise ValueError("Ambiguous or redundant sources for "+c+" edition "+edition)
        selections=[(1,None,full[0])] if full else sorted(splits)
        last=0
        base="EDU" if c=="EDU" else "SBC"+c
        target=output_dir/f"{base}-{edition}.jsonl"
        temporary=target.with_suffix(".jsonl.tmp")
        try:
            with temporary.open("w",encoding="utf8") as w:
                for start,end,p in selections:
                    sha=digest(p)
                    with fitz.open(p) as doc:
                        if start<=last or (end is not None and len(doc)!=end-start+1):
                            raise ValueError("Unexpected or overlapping range: "+p.name)
                        gap=(last+1,start-1) if start>last+1 else None
                        last=start+len(doc)-1
                        counts={"page_count":len(doc),"nonempty_text_pages":0,"numeric_printed_pages":0,
                                "roman_printed_pages":0,"image_review_pages":0,"short_text_pages":0}
                        form="GUIDANCE" if c=="EDU" else ("CR" if re.search(r"\bCR\b",p.name) or c=="401" else "CC")
                        for i,page in enumerate(doc):
                            txt=page.get_text()
                            # Preserve extraction exactly, including notices and blank pages.
                            label=page_label(c,txt,edition)
                            kind=page_kind(txt)
                            count=len(re.sub(r"\s+","",txt))
                            if count: counts["nonempty_text_pages"]+=1
                            if count<100: counts["short_text_pages"]+=1
                            if isinstance(label,int): counts["numeric_printed_pages"]+=1
                            elif label: counts["roman_printed_pages"]+=1
                            quality="NATIVE_TEXT_UNVERIFIED"
                            if c=="EDU": quality="IMAGE_REVIEW_REQUIRED";kind="GUIDANCE"
                            elif count<100: quality="IMAGE_OR_SPARSE_TEXT_REVIEW_REQUIRED"
                            if "REVIEW_REQUIRED" in quality: counts["image_review_pages"]+=1
                            row=dict(code=c,edition=edition,document_type=form,source_file=p.name,
                                     source_sha256=sha,text_sha256=text_digest(txt),
                                     file_page=i+1,original_pdf_page=start+i,printed_page=label,
                                     printed_page_basis="EXTRACTED_HEADER" if label is not None else "UNKNOWN",
                                     page_kind=kind,text_quality=quality,text=txt,extraction_method="PYMUPDF",
                                     authority_status="GUIDANCE_ONLY" if c=="EDU" else "MIXED_OR_UNCLASSIFIED_VISUAL_REVIEW_REQUIRED")
                            if c=="EDU":
                                # Fixed topic locators are valid only for the inventoried original.
                                known="3a9aa441c63710e977a052f12b317cef8d3099e99dbe1bb421c360d6e5eda663"
                                row["topic_hint"]=next((t for a,b,t in EDU_TOPICS if a<=i+1<=b), "") if sha==known else ""
                            w.write(json.dumps(row,ensure_ascii=False)+"\n")
                        audit.append(dict(code=c,edition=edition,document_type=form,file=p.name,sha256=sha,
                                          corpus_file=target.name,start=start,end=last,gap_before=gap,**counts))
            temporary.replace(target)
            # Retain old 2024/EDU paths for clients that do not yet understand editions.
            if edition==("2022" if c=="EDU" else "2024"):
                shutil.copyfile(target,output_dir/f"{base}.jsonl")
        except Exception:
            temporary.unlink(missing_ok=True)
            raise
    return audit

def corpus_candidates(declared, corpus):
    """Possible on-disk locations for one source declaration, in priority order."""
    corpus=Path(corpus)
    code=declared.get("code"); year=str(declared.get("edition"))
    base=("EDU" if code=="EDU" else "SBC"+str(code)) if code else None
    return ([corpus/declared["corpus_file"]] if declared.get("corpus_file") else
            [corpus/f"{base}-{year}.jsonl",corpus/f"{base}.jsonl"] if base else
            [corpus/f"NFPA{declared['standard']}-{year}.jsonl"] if declared.get("standard") else
            [corpus/f"{declared.get('source_id')}-{year}.jsonl"])

def audit_sources(expected, source_dir, corpus=None):
    """Recheck a supplied source register, never treat it as executed evidence.

    Validates source hashes/page counts and per-source corpus ordinals and hashes.
    This does not verify OCR, normative classification, or legal applicability.
    Missing private PDFs always leave validation incomplete.
    """
    if isinstance(expected,(str,Path)):
        expected=json.loads(Path(expected).read_text(encoding="utf8"))
    declarations=(expected if isinstance(expected,list) else
                  sum((expected.get(k,[]) for k in ("pdfs","nfpa_sources","supporting_sources")),[]))
    source_dir=Path(source_dir).resolve(); corpus=Path(corpus) if corpus is not None else None
    # Bind every source name to the exact file selected for its declaration.
    # A known source from another family/edition file is still contamination.
    allowed_names={}; corpus_families={}
    if corpus is not None:
        for declared in declarations:
            candidates=corpus_candidates(declared,corpus)
            if any(not p.resolve().is_relative_to(corpus.resolve()) for p in candidates):continue
            path=next((p.resolve() for p in candidates if p.is_file()),None)
            if path is None:continue
            allowed_names.setdefault(path,set()).add(declared.get("file"))
            family=(declared.get("code"),declared.get("standard"),declared.get("source_id"),str(declared.get("edition")))
            corpus_families.setdefault(path,set()).add(family)
    results=[]
    for declared in declarations:
        entry={"file":declared.get("file"),"edition":declared.get("edition"),"errors":[]}
        name=declared.get("file")
        if not isinstance(name,str) or Path(name).name!=name or not (source_dir/name).resolve().is_relative_to(source_dir):
            entry["status"]="UNSAFE_SOURCE_PATH";results.append(entry);continue
        source=source_dir/name
        if not source.is_file():
            entry["status"]="SOURCE_NOT_AVAILABLE";results.append(entry);continue
        entry["source_sha256"]=digest(source)
        if entry["source_sha256"]!=declared.get("sha256"):entry["errors"].append("SOURCE_HASH_MISMATCH")
        try:
            import fitz
            with fitz.open(source) as doc: entry["actual_page_count"]=len(doc)
        except Exception as exc:
            entry["errors"].append("SOURCE_UNREADABLE");entry["error_type"]=type(exc).__name__
        if entry.get("actual_page_count")!=declared.get("page_count"):entry["errors"].append("PAGE_COUNT_MISMATCH")
        if corpus is not None and "actual_page_count" in entry:
            year=str(declared.get("edition"))
            candidates=corpus_candidates(declared,corpus)
            if any(not f.resolve().is_relative_to(corpus.resolve()) for f in candidates):
                entry["errors"].append("UNSAFE_CORPUS_PATH");path=None
            else: path=next((p for p in candidates if p.is_file()),None)
            if path is None: entry["errors"].append("CORPUS_NOT_AVAILABLE")
            else:
                selected=path.resolve()
                if len(corpus_families.get(selected,set()))>1:entry["errors"].append("CORPUS_REGISTRY_FAMILY_CONFLICT")
                pages=[]; metadata_missing=False; pdf=None; poppler_texts=None
                try:
                    pdf=fitz.open(source)
                    for line in path.read_text(encoding="utf8").splitlines():
                        if not line.strip():continue
                        row=json.loads(line)
                        if not isinstance(row,dict):raise ValueError("Corpus page must be an object")
                        if row.get("source_file") not in allowed_names.get(selected,set()):
                            entry["errors"].append("UNDECLARED_OR_MISPLACED_CORPUS_SOURCE")
                            continue
                        if row.get("source_file")!=name:continue
                        if str(row.get("edition"))!=year:entry["errors"].append("CORPUS_EDITION_MISMATCH")
                        if not isinstance(row.get("text"),str):entry["errors"].append("INVALID_PAGE_TEXT");continue
                        if row.get("source_sha256")!=entry["source_sha256"]:entry["errors"].append("CORPUS_SOURCE_HASH_MISMATCH")
                        if "text_sha256" not in row:metadata_missing=True
                        elif row["text_sha256"]!=text_digest(row["text"]):entry["errors"].append("PAGE_TEXT_HASH_MISMATCH")
                        page_number=row.get("file_page",row.get("pdf_page"))
                        pages.append(page_number)
                        if type(page_number) is int and 1<=page_number<=len(pdf):
                            method=row.get("extraction_method","PYMUPDF")
                            if method=="POPPLER":
                                if poppler_texts is None:
                                    try:
                                        raw=subprocess.run(["pdftotext","-enc","UTF-8",str(source),"-"],check=True,capture_output=True,timeout=120).stdout.decode("utf8")
                                        poppler_texts=raw.split("\f")
                                    except (OSError,subprocess.SubprocessError):
                                        poppler_texts=[]
                                original=poppler_texts[page_number-1] if page_number<=len(poppler_texts) else None
                            elif method=="PYMUPDF":original=pdf[page_number-1].get_text()
                            else: original=None
                            if original is None:entry["errors"].append("EXTRACTION_RECHECK_UNAVAILABLE")
                            elif original!=row["text"]:entry["errors"].append("SOURCE_TEXT_MISMATCH")
                        if declared.get("code") and row.get("code")!=declared["code"]:entry["errors"].append("CORPUS_FAMILY_MISMATCH")
                        if declared.get("standard") and str(row.get("standard"))!=str(declared["standard"]):entry["errors"].append("CORPUS_FAMILY_MISMATCH")
                        if declared.get("source_id") and row.get("source_id")!=declared["source_id"]:entry["errors"].append("CORPUS_FAMILY_MISMATCH")
                        if declared.get("start") and type(page_number) is int and row.get("original_pdf_page")!=declared["start"]+page_number-1:entry["errors"].append("CORPUS_ORDINAL_MISMATCH")
                    entry["indexed_page_count"]=len(pages)
                    if pages!=list(range(1,entry.get("actual_page_count",0)+1)):entry["errors"].append("CORPUS_PAGE_COVERAGE_MISMATCH")
                    if metadata_missing:entry["errors"].append("INTEGRITY_METADATA_MISSING")
                except (ValueError,TypeError,OSError) as exc:
                    entry["errors"].append("CORPUS_INVALID");entry["error_type"]=type(exc).__name__
                finally:
                    if pdf is not None:pdf.close()
        entry["errors"]=sorted(set(entry["errors"]))
        entry["status"]="FAIL" if entry["errors"] else "PASS"
        results.append(entry)
    passed=sum(r["status"]=="PASS" for r in results)
    return {"status":"PASS" if results and passed==len(results) else "INCOMPLETE" if all(r["status"] in ("PASS","SOURCE_NOT_AVAILABLE") for r in results) else "FAIL",
            "declared_sources":len(declarations),"validated_sources":passed,"results":results,
            "limitation":"Source and index integrity only; OCR, visual evidence, normative status and engineering applicability are not verified."}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input_dir",type=Path);p.add_argument("output_dir",type=Path)
    p.add_argument("--audit",type=Path)
    p.add_argument("--verify-register",type=Path,help="Verify this declared source register instead of importing")
    a=p.parse_args(); result=audit_sources(a.verify_register,a.input_dir,a.output_dir) if a.verify_register else build(a.input_dir,a.output_dir)
    if a.audit: a.audit.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    else: print(json.dumps(result,ensure_ascii=False,indent=2))
    if a.verify_register and result["status"]!="PASS":raise SystemExit(2)
