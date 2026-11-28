"""Separate non-normative supporting library. Never a Saudi compliance source."""
import argparse, json, re
from pathlib import Path
from import_nfpa import digest
from import_pdfs import text_digest
from knowledge import DEFAULT, normalized, WORDS, STOP
SOURCES = {
    "CFI-I": (2022, "Fire inspector I handbook ✔️.pdf", "Fire Inspector I Candidate Handbook", "CERTIFICATION_AND_TRAINING_ONLY"),
    "FPH": (2008, "Fire Protection®️ Handbook-20 ED_ 2008.pdf", "Fire Protection Handbook, 20th edition", "HISTORICAL_ENGINEERING_BACKGROUND_ONLY"),
}
def build(src,dest):
    import fitz
    src,dest=Path(src),Path(dest)
    dest.mkdir(parents=True,exist_ok=True)
    audit=[]
    for key,(year,name,title,role) in SOURCES.items():
        path=src/name
        if not path.is_file():continue
        sha=digest(path); searchable=0; labels=0
        with fitz.open(path) as doc, (dest/f"{key}-{year}.jsonl").open("w",encoding="utf8") as out:
            for i,p in enumerate(doc):
                text=p.get_text()
                count=len(re.sub(r"\s","",text)); good=count>=100;searchable+=good
                label=None
                if key=="FPH":
                    # Only infer a candidate from a short header line ending in a folio.
                    for line in text.splitlines()[:5]:
                        m=re.search(r"(?:^|\s)(\d{1,2}-\d{1,4})\s*$",line.strip())
                        if m:label=m[1];break
                elif key=="CFI-I":
                    for line in text.splitlines()[:2]+text.splitlines()[-2:]:
                        if re.fullmatch(r"\s*"+str(i+1)+r"\s*",line):label=str(i+1);break
                labels+=label is not None
                row=dict(family="SUPPORTING",source_id=key,edition=year,source_file=name,source_sha256=sha,pdf_page=i+1,
                    printed_page=label,printed_page_basis="EXTRACTED_CANDIDATE" if label else "UNKNOWN",text=text,
                    text_sha256=text_digest(text),extraction_method="PYMUPDF",source_type="NON_NORMATIVE_SUPPORTING",
                    text_quality="EXTRACTED_TEXT_VISUAL_VERIFICATION_REQUIRED" if good else "IMAGE_OR_SPARSE_TEXT_REVIEW_REQUIRED",
                    role=role)
                out.write(json.dumps(row,ensure_ascii=False)+"\n")
            audit.append(dict(source_id=key,edition=year,file=name,title=title,sha256=sha,page_count=len(doc),
                  searchable_text_pages=searchable,printed_labels_detected=labels,role=role))
    return audit
def allowed(source,user_request):
    q=normalized(user_request or "")
    if re.search(r"\b(?:do not|don't|never|without|exclude|avoid)\b|لا تستخدم|لا ترجع|عدم استخدام|الكود السعودي فقط|فقط الكود السعودي",q):return False
    names={"CFI-I":r"\b(?:cfi[- ]?i|fire inspector i|candidate handbook)\b|دليل مفتش الحريق|دليل المفتش",
           "FPH":r"\b(?:fph|fire protection handbook)\b|دليل الحمايه من الحريق|هاندبوك الحريق|هاندبوك الحمايه"}
    # User must name the source and ask to use/review it.
    return bool(re.search(names[source],q) and re.search(r"\b(?:use|consult|explain|review|search|summarize|analyse|analyze|compare|according to|what does)\b|استخدم|ارجع|راجع|اشرح|ابحث|لخص|حلل|وفق|قارن|اريد|بدي",q))
def search(source,query,user_request,corpus=DEFAULT,limit=5,pdf_page=None):
    if source not in SOURCES:raise ValueError("Unknown supporting source")
    result=dict(source_id=source,edition=SOURCES[source][0],role=SOURCES[source][3],results=[],
        regulatory_status="NON_NORMATIVE_NOT_SBC_COMPLIANCE",review_status="ENGINEER_REVIEW_REQUIRED")
    if not allowed(source,user_request):return {**result,"status":"BLOCKED_NO_EXPLICIT_SUPPORTING_SOURCE_REQUEST"}
    if type(limit)!=int or not 1<=limit<=12:raise ValueError("limit must be 1–12")
    if pdf_page is not None and (type(pdf_page)!=int or pdf_page<1):raise ValueError("Invalid PDF page")
    path=Path(corpus)/f"{source}-{SOURCES[source][0]}.jsonl"
    if not path.is_file():return {**result,"status":"SOURCE_NOT_AVAILABLE"}
    q=normalized(query)
    expanded=[en for en,ar in WORDS.items() if any(normalized(w) in q for w in ar)]
    words=set(re.findall(r"[a-z][a-z-]{2,}",q+" "+" ".join(expanded)))-STOP
    hits=[]
    with path.open(encoding="utf8") as stream:
        for line in stream:
            r=json.loads(line)
            if r.get("source_id")!=source or r.get("edition")!=SOURCES[source][0]:continue
            if r.get("text_sha256") and r["text_sha256"]!=text_digest(r["text"]):raise ValueError("Supporting page text hash mismatch")
            if pdf_page is not None and r["pdf_page"]!=pdf_page:continue
            low=normalized(r["text"])
            matched=[w for w in words if re.search(r"\b"+re.escape(w)+r"s?\b",low)]
            if pdf_page is None and not matched:continue
            score=5*len(matched)+10*sum(x in low for x in expanded)
            if pdf_page is None and re.search(r"(?i)\b(?:contents|index)\b",r["text"][:150]):score-=12
            m=re.search(r"\b(?:"+"|".join(map(re.escape,matched))+r")\b",r["text"],re.I) if matched else None
            start=max(0,(m.start() if m else 0)-100)
            hits.append((score,r["pdf_page"],{**{k:v for k,v in r.items() if k!="text"},"excerpt":r["text"][start:start+2000],
                  "matched_terms":matched,"content_classification":"NON_NORMATIVE_SUPPORTING",
                  "quotation_status":"UNVERIFIED_EXTRACTION_CANDIDATE"}))
    hits.sort(key=lambda x:(-x[0],x[1]))
    return {**result,"status":"RESULTS" if hits else "NO_MATCH","results":[r for _,_,r in hits[:limit]],
       "warning":"Background or certification material only. Verify visual source, dates, and any referenced standards separately. Never use as adopted requirements."}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True)
    b=sub.add_parser("import");b.add_argument("input",type=Path);b.add_argument("output",type=Path)
    q=sub.add_parser("search");q.add_argument("source",choices=SOURCES);q.add_argument("query");q.add_argument("--user-request",required=True);q.add_argument("--corpus",type=Path,default=DEFAULT);q.add_argument("--limit",type=int,default=5);q.add_argument("--page",type=int)
    a=p.parse_args()
    result=build(a.input,a.output) if a.action=="import" else search(a.source,a.query,a.user_request,a.corpus,a.limit,a.page)
    print(json.dumps(result,ensure_ascii=False,indent=2))
