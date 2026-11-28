"""SBC-first referral gate and edition-aware NFPA evidence retrieval.
Workflow guard, not an access-control boundary. All results need engineer review.
"""
import argparse, collections, datetime, hashlib, json, re, unicodedata
from pathlib import Path
import knowledge as sbc
from import_nfpa import SOURCES, TOC72, TOC72_SECTIONS, TOC72_PDF_ORDINAL, SCAN72_SHA256
DEFAULT=sbc.DEFAULT
AUDIT_NAME="nfpa-source-audit.json"
INDEX_NAME="sbc-nfpa-links.json"
NORMATIVE=re.compile(r"\b(?:shall|must|is required to|are required to)\b",re.I)
REFERRAL=re.compile(r"\b(?:in accordance with|comply with|complies with|complying with|as specified in|as required by|as prescribed in|conform to|meeting the requirements of|requirements of|designed to|as set forth in|as outlined in)\b",re.I)
SECTION=re.compile(r"(?m)^[ \t]*(\d{3,4}(?:\.\d+)*(?:\([A-Za-z0-9]+\))?|\d{1,3}-\d+(?:\.\d+)+)[ \t]*(?:\n[ \t]*)?(?=[A-Z])")
STANDARDS=re.compile(r"\bNFPA[\s\u00a0-]*(\d{1,4}[A-Z]?)(?![\w])",re.I)
def number(n):
    m=re.fullmatch(r"(?:NFPA[\s-]*)?(\d{1,4}[A-Z]?)",str(n).strip(),re.I)
    if not m: raise ValueError("Specify a single NFPA standard")
    return m[1].upper()
def read_json(path,default):
    return json.loads(path.read_text(encoding="utf8")) if path.is_file() else default
def complete_catalog(corpus=DEFAULT,edition="2024"):
    """Read complete NFPA table rows across page breaks in the supplied 2024 PDFs.
    Row and section candidates are not proof of normative incorporation.
    """
    output={n:[] for n in SOURCES}
    # Fixed PDF ordinals were supplied only for the original 2024 documents.
    if str(edition)!="2024": return output
    ranges={"201":(2106,2109,"PCI"),"801":(1916,1920,"SBC"),"501":(675,676,"NSF")}
    row_start=re.compile(r"(?im)^[ \t]*0*(\d{1,4}[A-Z]?)[ \t]*[—–‒-][ \t]*(\d{4}|\d{2})[ \t]*(?:\n|$)")
    for code,(lo,hi,end_name) in ranges.items():
        pieces=[]; offsets=[]; cursor=0
        for r in sbc.evidence_pages(corpus,code):
            pg=r["original_pdf_page"]
            if not lo<=pg<=hi or r.get("page_kind")!="REFERENCED_STANDARDS" or not r.get("source_file","").startswith("SBC "+code+" 2024 - "):continue
            txt=r["text"]
            if pg==lo or code=="501":
                m=re.search(r"(?m)^[ \t]*NFPA[ \t]*$",txt)
                if not m:continue
                txt=txt[m.end():]
            else:
                # Strip only the known page header; preserve continued table cells.
                txt=re.sub(r"(?is)^CHAPTER [^\n]*\n\s*SBC\s+\d+\s*-\s*(?:CC|CR)\s*-\s*2024\s*\n\s*\d+\s*\n","",txt,count=1)
            if pg==hi:
                end=re.search(r"(?m)^[ \t]*"+end_name+r"[ \t]*$",txt)
                if end:txt=txt[:end.start()]
            txt=re.sub(r"(?m)^[ \t]*[-y][ \t]*$","",txt)
            offsets.append((cursor,r));pieces.append(txt+"\n");cursor+=len(txt)+1
        joined="".join(pieces);starts=list(row_start.finditer(joined))
        for j,m in enumerate(starts):
            n=m[1].upper()
            if n not in output:continue
            y=int(m[2]);y=y if len(m[2])==4 else (2000+y if y<50 else 1900+y)
            end=starts[j+1].start() if j+1<len(starts) else len(joined)
            excerpt=joined[m.start():end].strip()
            first=next((i for i in range(len(offsets)-1,-1,-1) if offsets[i][0]<=m.start()),None)
            if first is None:continue
            source=offsets[first][1]
            pages=[v["original_pdf_page"] for i,(o,v) in enumerate(offsets) if i>=first and o<end]
            clauses=sorted(set(re.findall(r"(?<![\d.])\d{3,4}(?:\.\d+)+(?:\(\d+\))?(?![\d.])",excerpt)))
            output[n].append(dict(code=code,edition=source["edition"],source_file=source["source_file"],
                       original_pdf_page=source["original_pdf_page"],printed_page=source.get("printed_page"),
                       pdf_pages=pages,standard="NFPA "+n,listed_edition_candidate=y,edition_as_printed=m[2],
                       excerpt=excerpt,listed_clause_candidates=clauses,evidence_status="SBC_REFERENCE_TABLE_ROW_CANDIDATE"))
    return output

def build_links(corpus=DEFAULT,edition="2024"):
    """Build candidate direct-provision edges and edition-table metadata.
    The automated candidate extraction is deliberately conservative. An absent
    edge is not proof of absence; review the actual SBC pages manually.
    """
    corpus=Path(corpus)
    tables=complete_catalog(corpus,edition)
    edges=[]
    for code in ("201","801","501","401"):
        for row in sbc.evidence_pages(corpus,code,edition):
            if row.get("page_kind") in ("CONTENTS","INDEX","BIBLIOGRAPHY","REFERENCED_STANDARDS"):continue
            text=row["text"]
            if not STANDARDS.search(text):continue
            matches=list(SECTION.finditer(text))
            for i,m in enumerate(matches):
                start=m.start()
                end=matches[i+1].start() if i+1<len(matches) else len(text)
                block=text[start:end].split("❖",1)[0].strip()
                # Exclude cross-reference fragments that begin with a number.
                if re.match(r"(?is)^\s*"+re.escape(m[1])+r"\s+(?:where|when|and|or|for|in|of|shall|is|are|as|to|the following)\b",block):continue
                compact=" ".join(block.split())
                if not NORMATIVE.search(compact):continue
                for sm in STANDARDS.finditer(compact):
                    n=sm[1].upper()
                    if n not in SOURCES:continue
                    before=compact[max(0,sm.start()-230):sm.start()]
                    if not REFERRAL.search(before):continue
                    if re.search(r"\b(?:see|commentary|bibliography)\b",before[-45:],re.I):continue
                    edges.append(dict(code=code,sbc_edition=row["edition"],section=m[1],standard=n,
                       source_file=row["source_file"],pdf_page=row["original_pdf_page"],printed_page=row.get("printed_page"),
                       excerpt=block[:2200],status="DIRECT_REFERRAL_CANDIDATE_VISUAL_AND_SCOPE_REVIEW_REQUIRED"))
    # deterministic deduplication by provenance
    uniq={(e["code"],e["section"],e["standard"],e["pdf_page"]):e for e in edges}
    table_edges=[dict(code=r["code"],section=section,standard=n,listed_edition_candidate=r["listed_edition_candidate"],
                    pdf_pages=r["pdf_pages"],status="CATALOG_ONLY_NOT_PERMISSION")
                 for n,entries in tables.items() for r in entries for section in r["listed_clause_candidates"]]
    return {"schema_version":2,"catalog":tables,"catalog_clause_candidates":table_edges,"direct_referral_candidates":list(uniq.values()),
            "warning":"Candidate links, not a complete or legally verified mapping. Confirm clause text, scope, exceptions, adopted edition and amendments."}
def explicit_request(user_request,n):
    """Conservative literal gate. The host must pass the user's actual message,
    not a fabricated paraphrase, and determine intent. Not a semantic classifier.
    """
    q=sbc.normalized(user_request or "")
    if not q:return False
    if re.search(r"\b(?:do not|don't|dont|never|without|exclude|not use|avoid)\b|(?:لا\s*(?:تستخدم|تستعمل|تعتمد|ترجع)|دون استخدام|بدون استخدام|عدم استخدام|فقط الكود السعودي|الكود السعودي فقط)",q):
        return False
    ids={x.upper() for x in STANDARDS.findall(q)}
    if ids and n not in ids:return False
    if not re.search(r"\bnfpa\b|ان اف بي ايه",q,re.I):return False
    # Merely mentioning NFPA or asking whether SBC cites it is not explicit use.
    if re.search(r"(?:هل|whether|does|is there).{0,100}(?:يحيل|يشير|يذكر|references?|cites?|mentions?)",q,re.I):return False
    return bool(re.search(r"\b(?:use|apply|according to|per|compare|consult|analyze|analyse|review|explain|search|calculate|design|based on|what does|what is)\b|(?:استخدم|استعمل|اعتمد|حسب|بحسب|وفقا|وفق|قارن|ارجع|ابحث|اشرح|حلل|صمم|احسب|راجع|ماذا يقول|ماذا ينص|ما متطلبات|اريد|بدي)",q,re.I))
def nfpa_pages(n,y,corpus=DEFAULT):
    n=number(n);y=int(y)
    p=Path(corpus)/f"NFPA{number(n)}-{int(y)}.jsonl"
    if not p.is_file():return
    with p.open(encoding="utf8") as f:
        for line in f:
            if not line.strip():continue
            r=json.loads(line)
            if r.get("family")=="NFPA" and str(r.get("standard"))==n and str(r.get("edition"))==str(y):
                if r.get("text_sha256") and r["text_sha256"]!=hashlib.sha256(r["text"].encode("utf8")).hexdigest():
                    raise ValueError("NFPA page text hash mismatch")
                yield r
def candidate_heading(ref,text,label=None):
    if label: return sbc.reference_anchor(ref,text,label)
    # Only relax whitespace inside dotted numeric identifiers for extraction artifacts.
    # It is a search candidate, not corrected text or a verified clause.
    patt=r"\s*".join(re.escape(c) for c in ref)
    return re.search(r"(?m)^[ \t]*(?:[NΔ•*]\s*)?"+patt+r"(?![\d.])(?:\*|[ \t]|\n)",text)
def retrieve(n,y,query,corpus=DEFAULT,limit=5,pdf_page=None,adjacent=0):
    if type(limit)!=int or not 1<=limit<=12:raise ValueError("limit 1–12")
    if type(adjacent)!=int or not 0<=adjacent<=3:raise ValueError("adjacent 0–3")
    rows=list(nfpa_pages(n,y,corpus))
    if not rows:return {"status":"SOURCE_NOT_AVAILABLE","results":[]}
    q=sbc.normalized(query or "")
    if pdf_page is not None:
        if type(pdf_page)!=int or pdf_page<1:raise ValueError("positive PDF page required")
        hits=[r for r in rows if abs(r["pdf_page"]-pdf_page)<=adjacent]
        out=[]
        for r in hits:
            a={k:v for k,v in r.items() if k!="text"}
            a["quotation_status"]="UNVERIFIED_EXTRACTION_CANDIDATE"
            a["content_classification"]="ANNEX_OR_NORMATIVE_STATUS_REVIEW_REQUIRED"
            if r["text_quality"].startswith("IMAGE"):a["excerpt"]="";a["visual_review_required"]=True
            else:a["excerpt"]=r["text"]
            out.append(a)
        return {"status":"IMAGE_REVIEW_REQUIRED" if n=="72" and y==2022 and hits else "RESULTS" if hits else "NO_MATCH","results":out}
    if n=="72" and y==2022 and all(not r["text"].strip() for r in rows):
        if rows[0].get("source_sha256")!=SCAN72_SHA256:
            return {"status":"IMAGE_REVIEW_REQUIRED","results":[],
                    "warning":"Different or unverified scan; fixed TOC PDF locators are not applicable. Inspect the original document."}
        qexp=" ".join([q]+[en for en,ar in sbc.WORDS.items() if any(sbc.normalized(w) in q for w in ar)])
        terms=set(re.findall(r"[a-z]{3,}",qexp))-sbc.STOP-{"nfpa","alarm","fire"}
        fullsection=re.search(r"(?<![\d.])(\d{1,2}\.\d+)(?:\.\d+)*(?![\d.])",q)
        if fullsection and fullsection[1] in TOC72_SECTIONS:
            printed,title=TOC72_SECTIONS[fullsection[1]]
            return {"status":"IMAGE_REVIEW_REQUIRED","results":[dict(standard=n,edition=y,section_hint=fullsection[1],topic=title,
                 printed_page_hint=f"72-{printed}",pdf_page_hint=TOC72_PDF_ORDINAL[printed],source_file=rows[0]["source_file"],
                 evidence_status="UPSTREAM_ATTESTED_LOCATOR_NOT_REVERIFIED",toc_pdf_pages=[21,22])],
                 "source_pdf":"references/private_sources/NFPA72-2022-scan.pdf",
                 "warning":"Upstream subsection locator for the pinned hash, not reverified in this release; inspect actual printed header, clause and adjacent pages. No OCR or numerical evidence."}
        section=re.search(r"(?<![\d.])(\d{1,2})\.\d+",q)
        chapter=re.search(r"(?:chapter|الفصل)\s*(\d{1,2})",q)
        requested=(section or chapter)
        candidates=[]
        for printed,ch,title in TOC72:
            score=4*sum(t in title.lower() for t in terms)
            if requested and requested[1]==ch:score+=100
            if score:candidates.append((score,printed,ch,title))
        if not candidates:candidates=[(0,printed,ch,title) for printed,ch,title in TOC72]
        candidates.sort(key=lambda a:(-a[0],a[1]))
        return {"status":"IMAGE_REVIEW_REQUIRED","results":[dict(standard=n,edition=y,chapter=ch,topic=title,
                 printed_page_hint=f"72-{printed}",pdf_page_hint=TOC72_PDF_ORDINAL[printed],source_file=rows[0]["source_file"],
                 evidence_status="UPSTREAM_ATTESTED_LOCATOR_NOT_REVERIFIED",toc_pdf_pages=[21,22]) for _,printed,ch,title in candidates[:limit]],
                 "source_pdf":"references/private_sources/NFPA72-2022-scan.pdf",
                 "warning":"Upstream chapter locator for the pinned hash, not reverified in this release; inspect the original header and provision. No OCR or numerical evidence."}
    refs=re.findall(r"(?<![\w.])(?:[a-z]\.)?\d{1,2}(?:\.\d+)+(?![\d.])",q)
    label="table" if re.search(r"\btable\s+\d|(?:الجدول|جدول)\s+\d",q) else "figure" if re.search(r"\bfigure\s+\d|(?:الشكل|شكل)\s+\d",q) else None
    expanded=[en for en,ar in sbc.WORDS.items() if any(sbc.normalized(w) in q for w in ar)]
    terms=set(re.findall(r"[a-z][a-z-]{2,}",q+" "+" ".join(expanded)))-sbc.STOP-{"nfpa"}
    hits=[]
    for r in rows:
        if r["text_quality"].startswith("IMAGE"):continue
        if r["page_kind"]=="FRONT_MATTER":continue
        txt=r["text"]; low=sbc.normalized(txt)
        anchors=[(x,candidate_heading(x,txt,label)) for x in refs];anchors=[(x,m) for x,m in anchors if m]
        words=[t for t in terms if re.search(r"\b"+re.escape(t)+r"s?\b",low)]
        if refs and not anchors:continue
        if not refs and not words:continue
        score=80*len(anchors)+5*len(words)+12*sum(phrase in low for phrase in expanded)+8*sum(phrase in low and phrase in q for phrase in sbc.WORDS)
        if r["page_kind"] in ("CONTENTS","INDEX_CANDIDATE"):score-=30
        if r["page_kind"]=="ANNEX_CANDIDATE":score-=10
        center=anchors[0][1].start() if anchors else 0
        if not anchors and words:
            m=re.search(r"\b(?:"+"|".join(map(re.escape,words))+r")\b",txt,re.I);center=m.start() if m else 0
        start=max(0,center-160)
        hits.append((score,r["pdf_page"],{**{k:v for k,v in r.items() if k!="text"},"excerpt":txt[start:start+2400],
                     "matched_heading_candidates":[x for x,m in anchors],"matched_terms":words,
                     "evidence_status":"NFPA_EDITION_SPECIFIC_UNVERIFIED_TEXT",
                     "content_classification":"ANNEX_STATUS_REVIEW_REQUIRED" if r.get("page_kind")=="ANNEX_CANDIDATE" else "NORMATIVE_STATUS_REVIEW_REQUIRED",
                     "quotation_status":"UNVERIFIED_EXTRACTION_CANDIDATE"}))
    hits.sort(key=lambda x:(-x[0],x[1]))
    return {"status":"RESULTS" if hits else "NO_MATCH","results":[r for _,_,r in hits[:limit]],
            "warning":"Inspect the original page, chapter, annex status, tables, figures, exceptions, errata and TIA. Text extraction may corrupt words or numbers."}
def verify_referral(index,code,section,n,sbc_edition,nfpa_edition,corpus):
    """Only a separately reviewed normative record pinned to current evidence qualifies.
    This validates consistency; the reviewer attestation remains a human responsibility.
    """
    for item in index.get("verified_referrals",[]):
        if not (item.get("code")==code and item.get("section")==section and item.get("standard")==n
                and str(item.get("sbc_edition"))==sbc_edition and item.get("nfpa_edition")==nfpa_edition
                and item.get("verification_status")=="VERIFIED_NORMATIVE_REFERRAL"
                and isinstance(item.get("reviewer"),str) and item["reviewer"].strip()
                and isinstance(item.get("reviewed_at"),str)):
            continue
        try: datetime.datetime.fromisoformat(item["reviewed_at"].replace("Z","+00:00"))
        except ValueError: continue
        for row in sbc.evidence_pages(corpus,code,sbc_edition):
            if row.get("original_pdf_page")!=item.get("pdf_page") or row.get("source_file")!=item.get("source_file"): continue
            if row.get("text_sha256")!=item.get("text_sha256"): continue
            if row.get("source_type")=="COMMENTARY" or row.get("page_kind") in ("CONTENTS","INDEX","REFERENCED_STANDARDS","BIBLIOGRAPHY"): continue
            quote=item.get("normative_quote","")
            if not sbc.reference_anchor(section,quote) or not NORMATIVE.search(quote) or not REFERRAL.search(quote): continue
            if "❖" in quote or not any(x.upper()==n for x in STANDARDS.findall(quote)): continue
            if quote not in row["text"].split("❖",1)[0]: continue
            mentions=[m for m in STANDARDS.finditer(quote) if m[1].upper()==n]
            if not any(REFERRAL.search(quote[max(0,m.start()-230):m.start()]) for m in mentions): continue
            checked=sbc.verify_quote(row,quote,item.get("source_sha256"))
            if checked["status"]=="EXACT_EXTRACTION_QUOTE_MATCHED":
                return {k:v for k,v in item.items() if k!="normative_quote"}
    return None

def route(n,query="",mode="sbc",user_request=None,sbc_code=None,sbc_section=None,
          edition=None,applicability_confirmed=False,corpus=DEFAULT,limit=5,pdf_page=None,adjacent=0,sbc_edition="2024"):
    n=number(n); corpus=Path(corpus)
    sbc_edition=sbc.selected_edition(sbc_code,sbc_edition)
    index=read_json(corpus/INDEX_NAME,{})
    catalog=[x for x in index.get("catalog",{}).get(n,[]) if str(x.get("edition","2024"))==sbc_edition]
    if not catalog and sbc_edition=="2024":catalog=sbc.standard_catalog(n,corpus)["results"]
    available=sorted({int(m.group(1)) for p in corpus.glob(f"NFPA{n}-*.jsonl")
                      if (m:=re.fullmatch(r"NFPA"+re.escape(n)+r"-(\d{4})\.jsonl",p.name))})
    result=dict(standard="NFPA "+n,mode=mode,available_editions=available,
                sbc_catalog_candidates=catalog,results=[],review_status="ENGINEER_REVIEW_REQUIRED",
                regulatory_status="NOT_A_COMPLIANCE_DETERMINATION")
    if mode=="sbc" or (user_request and re.search(r"(?:لا\s*(?:تستخدم|تستعمل|تعتمد|ترجع)|دون استخدام|بدون استخدام|عدم استخدام|فقط الكود السعودي|الكود السعودي فقط|\b(?:do not|never|without)\s+(?:use|consult|apply)\s+nfpa\b)",sbc.normalized(user_request),re.I)):
        return {**result,"status":"NFPA_BLOCKED_DEFAULT_SBC_ONLY"}
    if mode=="explicit":
        if not explicit_request(user_request,n):
            return {**result,"status":"NFPA_BLOCKED_NO_EXPLICIT_REQUEST"}
        # Do not substitute an explicitly requested year.
        user_years={int(y) for y in re.findall(r"\b(?:19|20)\d{2}\b",sbc.normalized(user_request))}
        if edition is not None and user_years and int(edition) not in user_years:
            return {**result,"status":"REQUESTED_EDITION_MISMATCH"}
        if edition is None and len(user_years)==1:edition=next(iter(user_years))
        if edition is None and len(user_years)>1:return {**result,"status":"EDITION_SELECTION_REQUIRED"}
        if edition is None and len(available)==1:edition=available[0]
        if edition is None:return {**result,"status":"EDITION_SELECTION_REQUIRED" if available else "SOURCE_NOT_AVAILABLE"}
        if int(edition) not in available:return {**result,"status":"REQUESTED_EDITION_UNAVAILABLE","requested_edition":int(edition)}
        data=retrieve(n,int(edition),query,corpus,limit,pdf_page,adjacent)
        return {**result,**data,"selected_edition":int(edition),"permission_basis":"EXPLICIT_USER_REQUEST",
                "regulatory_status":"USER_REQUESTED_NFPA_ANALYSIS_ONLY_NOT_SBC_COMPLIANCE"}
    if mode!="referral":raise ValueError("Invalid mode")
    if sbc_code not in ("201","401","501","801") or not sbc_section:
        return {**result,"status":"SBC_CLAUSE_REQUIRED"}
    links=[x for x in index.get("direct_referral_candidates",[]) if x["code"]==sbc_code and x["section"]==sbc_section and x["standard"]==n and str(x.get("sbc_edition","2024"))==sbc_edition]
    result["sbc_referral_candidates"]=links
    if not links:return {**result,"status":"SBC_DIRECT_REFERRAL_NOT_ESTABLISHED"}
    # Match edition within referring SBC family; never choose latest or merge conflicts.
    editions=sorted({int(x["listed_edition_candidate"]) for x in catalog if x["code"]==sbc_code and str(x.get("edition","2024"))==sbc_edition})
    result["referring_sbc_edition_candidates"]=editions
    if len(editions)!=1:return {**result,"status":"REFERENCED_EDITION_UNRESOLVED"}
    required=editions[0];result["required_edition_candidate"]=required
    if edition is not None and int(edition)!=required:return {**result,"status":"REFERENCED_EDITION_SUBSTITUTION_BLOCKED"}
    if required not in available:return {**result,"status":"REFERENCED_EDITION_UNAVAILABLE","permission_basis":"SBC_REFERRAL_CANDIDATE",
            "warning":"Do not substitute the supplied edition. Retrieve the exact referenced edition from an authorized source, or obtain an explicit user request for a separate non-governing comparison."}
    if applicability_confirmed is not True:return {**result,"status":"SBC_SCOPE_AND_EDITION_REVIEW_REQUIRED"}
    verified=verify_referral(index,sbc_code,sbc_section,n,sbc_edition,required,corpus)
    if not verified:return {**result,"status":"SBC_NORMATIVE_REFERRAL_VERIFICATION_REQUIRED",
        "warning":"Candidate extraction and a scope checkbox cannot establish a normative referral. Pin a reviewed clause, exact source/page hashes and edition."}
    result["verified_referral"]=verified
    data=retrieve(n,required,query,corpus,limit,pdf_page,adjacent)
    return {**result,**data,"selected_edition":required,"permission_basis":"SOURCE_PINNED_NORMATIVE_REFERRAL_AND_SCOPE_REVIEW",
            "regulatory_status":"REFERENCED_STANDARD_EVIDENCE_CANDIDATES_NOT_FINAL_COMPLIANCE"}
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("standard");a.add_argument("query",nargs="?",default="")
    a.add_argument("--mode",choices=("sbc","explicit","referral"),default="sbc")
    a.add_argument("--user-request");a.add_argument("--sbc-code");a.add_argument("--sbc-section")
    a.add_argument("--edition",type=int);a.add_argument("--applicability-confirmed",action="store_true")
    a.add_argument("--sbc-edition",default="2024")
    a.add_argument("--corpus",type=Path,default=DEFAULT);a.add_argument("--limit",type=int,default=5)
    a.add_argument("--page",type=int);a.add_argument("--adjacent",type=int,default=0)
    x=a.parse_args()
    print(json.dumps(route(x.standard,x.query,x.mode,x.user_request,x.sbc_code,x.sbc_section,
                x.edition,x.applicability_confirmed,x.corpus,x.limit,x.page,x.adjacent,x.sbc_edition),ensure_ascii=False,indent=2))
if __name__=="__main__":main()
