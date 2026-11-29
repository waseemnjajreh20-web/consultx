"""Deterministic multilingual retrieval over authorized page evidence.
Results are candidates, not verified engineering conclusions.
"""
import argparse, collections, json, math, re, unicodedata
from pathlib import Path
DEFAULT=Path(__file__).resolve().parents[1]/"references"/"corpus"
CODES=("201","401","501","801","EDU")
WORDS={
"occupant load":("الحمل الإشغالي","عدد الشاغلين","حمل الاشغال","حمل الإشغالي"),
"sprinkler":("رشاش","مرش","الرش الآلي","رشاشات","الرشاشات"),
"fire alarm":("إنذار","الإنذار","كشف الحريق"),
"means of egress":("الإخلاء","الهروب","المخارج","مخرج","سبل الهروب"),
"travel distance":("مسافة الهروب","مسافة الانتقال","مسافة الوصول"),
"fire pump":("مضخة الحريق","مضخات الحريق","مضخة"),
"standpipe":("ستاندبايب","أنابيب رأسية","شبكة المواسير الرأسية"),
"smoke control":("التحكم بالدخان","السيطرة على الدخان","سحب الدخان","التحكم في الدخان"),
"stairway pressurization":("ضغط السلالم","ضغط الدرج","ضغط الدخان"),
"fire resistance":("مقاومة الحريق","مقاومة للحريق","الفواصل"),
"warehouse storage":("مستودع","مستودعات","مخزن","تخزين"),
"mercantile":("محل تجاري","محلات تجارية","تجاري"),
"hazardous materials":("مواد خطرة","المواد الخطرة"),
"fire department access":("وصول الدفاع المدني","وصول سيارات الإطفاء"),
"ventilation":("تهوية","التهوية","تهوية ميكانيكية"),
"exhaust":("عادم","شفط","طرد الهواء","استخراج الهواء"),
"duct":("مجاري الهواء","دكت","قنوات الهواء"),
"fire damper":("مخمد حريق","مخمدات الحريق","دامبر حريق","صمام حريق"),
"smoke damper":("مخمد دخان","مخمدات الدخان","دامبر دخان"),
"commercial cooking":("مطابخ تجارية","مطبخ تجاري","مطابخ"),
"kitchen hood":("هود","غطاء المطبخ","شفاط المطبخ"),
"refrigerant":("وسيط التبريد","غاز التبريد","مبردات"),
"mechanical":("ميكانيكي","الميكانيكي"),
"emergency lighting":("إنارة الطوارئ","إضاءة الطوارئ","الإنارة الاحتياطية"),
"safety services":("خدمات السلامة","دوائر السلامة","مصادر السلامة"),
"emergency power":("كهرباء الطوارئ","طاقة الطوارئ","التغذية الاحتياطية"),
"earthing":("تأريض","التأريض"),
"electrical":("كهرباء","كهربائي","كهربائية","الكهربائي"),
"short circuit":("قصر الدائرة","تيار القصر","قصر كهربائي"),
"cable":("كابل","كابلات","الكابلات"),
"overcurrent":("زيادة التيار","تيار زائد"),
"educational":("مباني التعليم","مدرسة","مدارس","تعليمي","تعليمية","المدرسة","المدارس"),
"licensing":("ترخيص","الترخيص","التصريح","رحلة المستثمر"),
"housekeeping":("النظافة العامة","نظافة"),
"external inspection":("الكشف الخارجي","التفتيش الخارجي"),
"flammable finishes":("تشطيبات قابلة للاشتعال","الدهان القابل للاشتعال","رش الدهان"),
"high-piled storage":("تخزين مرتفع","تخزين عالي","التخزين المرتفع"),
"fire door":("باب حريق","أبواب حريق","أبواب مقاومة للحريق"),
"fire barrier":("حاجز حريق","حواجز الحريق","فواصل حريق"),
"accessibility":("إمكانية الوصول","ذوي الإعاقة","ذوي الاحتياجات"),
}
WORDS.update({
"water tank":("خزان الحريق","خزانات الحريق","خزان مياه","خزان مياه الحريق"),
"flammable liquid":("سوائل قابلة للاشتعال","السائل القابل للاشتعال","سوائل قابلة للاحتراق","السوائل القابلة للاشتعال","السوائل القابلة للاحتراق"),
"fuel dispensing":("محطة وقود","محطات الوقود","تعبئة الوقود","توزيع الوقود"),
"repair garage":("ورشة سيارات","ورش السيارات","ورشة إصلاح السيارات"),
"dip tank":("أحواض الغمر","حوض الغمر","الغمس"),
"coating":("الطلاء","طلاء","عمليات الطلاء","التغطية"),
"stationary engine":("محركات ثابتة","محرك ثابت","محرك احتراق","محركات الاحتراق"),
"gas turbine":("توربين غازي","توربينات الغاز"),
"oxygen fuel gas":("الأكسجين والغاز","غاز الوقود والأكسجين","أكسجين","اكسجين"),
"welding cutting":("لحام","اللحام","القطع","أعمال اللحام"),
"smoke detector":("كاشف دخان","كواشف الدخان","كاشف الدخان","حساس دخان"),
"heat detector":("كاشف حرارة","كواشف الحرارة","حساس حرارة"),
"notification appliances":("أجهزة التنبيه","أجهزة الإخطار","صافرة","صفارات الإنذار"),
"fire alarm power supplies":("بطاريات الإنذار","بطارية الإنذار","مصدر تغذية لوحة الإنذار"),
"life safety":("سلامة الأرواح","سلامة الحياة"),
"fire pump performance":("أداء مضخة الحريق","منحنى المضخة"),
"sprinkler spacing":("تباعد الرشاشات","المسافة بين الرشاشات","مسافات الرشاشات"),
})
WORDS.update({
"hydrogen":("الهيدروجين","هيدروجين"),
"foam":("رغوة","الرغوة","رغاوي","الرغاوي","الفوم","فوم"),
"foam water":("رغوة وماء","الرغوة والماء","رغوي مائي"),
"emergency symbols":("رموز السلامة","رموز الطوارئ","رموز الحريق"),
"fire inspection":("تفتيش الحريق","التفتيش","فحص الحريق"),
"fire dynamics":("ديناميكا الحريق","ديناميكيات الحريق"),
"heat release rate":("معدل انطلاق الحرارة","معدل إطلاق الحرارة","معدل تحرر الحرارة"),
})
STOP=set("a an the for of to and or is are what how in on with shall must requirements requirement code saudi sbc according need required section table figure annex".split())
TRANS=str.maketrans("أإآٱى٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹","ااااي01234567890123456789")
def normalized(text):
    t=unicodedata.normalize("NFKC",text).casefold().translate(TRANS)
    t=re.sub(r"[\u064b-\u065f\u0670\u0640\u200e\u200f\u202a-\u202e\u2066-\u2069]","",t)
    return re.sub(r"\s+"," ",t).strip()
# Electrical references also use hyphen and colon notation. Preserve punctuation.
REF_PATTERN=r'(?:[a-z]?\d{2,4}(?:[-:]\d+)+(?:\.\d+)*|[a-z]?\d{3,4}(?:\.\d+)+)(?:\([a-z0-9]+\))*'
LABEL_PATTERN=r'(?:section|table|figure|annex|article|الماده|ماده|البند|بند|الجدول|جدول|الشكل|شكل|ملحق)'
def route(query,code=None):
    q=normalized(query)
    if code is not None and code not in CODES: raise ValueError("Unknown source family")
    explicit=set(re.findall(r'\bsbc[\s-]*(201|401|501|801)\b',q))
    if re.search(r'\b(?:edu|education guide|group e guide)\b|دليل.*(?:التعليم|المدارس)',q): explicit.add("EDU")
    if code is None and len(explicit)==1: code=next(iter(explicit))
    expanded=[en for en,ar in WORDS.items() if any(normalized(w) in q for w in ar)]
    if code is None and not explicit and ("occupant load" in q or "occupant load" in expanded):
        mixed=any(x in expanded or x in q for x in ("sprinkler","fire alarm","means of egress","travel distance","smoke control","fire pump","standpipe","educational","ventilation","electrical"))
        if not mixed: code="201"
    clean=re.sub(r'\bsbc[\s-]*(201|401|501|801)\b',' ',q)
    clean=re.sub(r'\b20(?:18|22|24|21)\b',' ',clean)
    refs=set(re.findall(r'(?<![\w.])'+REF_PATTERN+r'(?![\w.])',clean))
    refs.update(re.findall(LABEL_PATTERN+r'\s+(\d{2,4})(?![\d.:-])',clean))
    # Handles NFPA references without pretending to have NFPA originals.
    standards=sorted(set(re.findall(r'\bnfpa\s*[- ]?\s*(\d{1,4}[a-z]?)\b',clean)))
    clean=re.sub(r'\bnfpa\s*[- ]?\s*\d{1,4}[a-z]?\b',' ',clean)
    terms=set(re.findall(r'[a-z][a-z-]{2,}',clean+" "+" ".join(expanded)))-STOP-{"edu"}
    return code, sorted(refs), sorted(terms), expanded, explicit, standards
def evidence_pages(directory,code=None):
    directory=Path(directory)
    for book in ([code] if code else CODES):
        path=directory/f"{'EDU' if book=='EDU' else 'SBC'+book}.jsonl"
        if not path.is_file(): continue
        with path.open(encoding="utf8") as f:
            for line in f:
                if line.strip():
                    r=json.loads(line)
                    if r.get("code")==book and r.get("edition")==("2022" if book=="EDU" else "2024") and isinstance(r.get("text"),str):
                        yield r
def reference_anchor(ref,text,label=None):
    prefix=rf'{label}[ \t\n]+' if label else r'(?:(?:section|article)[ \t\n]+)?'
    pat=r'(?im)^[ \t]*'+prefix+re.escape(ref)+r'(?![\w.:(-])(?=[ \t\n]|$)'
    for m in re.finditer(pat,text):
        after=text[m.end():m.end()+100].lstrip()
        if label:
            # A real caption is typically followed by a new line and a title;
            # reject incidental sentences even when they begin with "Table".
            tail=text[m.end():m.end()+180]
            if not re.match(r"[ \t]*\r?\n[ \t]*(?:[A-Z][A-Z0-9 /,()\-–—]{3,}|[A-Z][a-z]+(?:[ \t]+[\w-]+){1,})",tail):
                # Inline uppercase captions are accepted, ordinary prose is not.
                if not re.match(r"[ \t]+[A-Z][A-Z0-9 /,()\-–—]{5,}",tail): continue
            if re.match(r"(?i)(?:to|establishes|presents|provides|shows|is|shall|lists|contains|requires|and|or|for|of|in|has)\b",after): continue
        if not label and re.match(r"(?i)(?:and|or|through|to|is|are|of|for|in|shall|must|above|below)\b",after): continue
        if not label and after.startswith((",",".",";",")")): continue
        return m
    return None
def page(c,n,corpus=DEFAULT,adjacent=0):
    if c not in CODES or type(n)!=int or n<1 or type(adjacent)!=int or not 0<=adjacent<=3:
        raise ValueError("Invalid source/page/adjacent")
    results=[]
    for r in evidence_pages(corpus,c):
        if abs(r["original_pdf_page"]-n)<=adjacent:
            results.append(r)
    return {"status":"RESULTS" if results else "NO_MATCH","results":results,
            "warning":"Text extraction only; inspect source page visually. EDU text is unreliable."}
def search(query,code=None,limit=5,corpus=DEFAULT):
    if not isinstance(query,str) or not query.strip() or len(query)>4000: raise ValueError("Invalid query")
    if type(limit)!=int or not 1<=limit<=12: raise ValueError("Limit must be 1–12")
    code,refs,terms,phrases,explicit,standards=route(query,code)
    q=normalized(query)
    if not refs and not terms and not standards:
        return {"status":"QUERY_NEEDS_TERMS","results":[],"code_filter":code,"warning":"Use a clause or English technical keywords; Arabic glossary is limited."}
    label=("table" if re.search(r"\btable\s+\d|(?:الجدول|جدول)\s+\d",q) else
           "figure" if re.search(r"\bfigure\s+\d|(?:الشكل|شكل)\s+\d",q) else None)
    rows=[]; scanned=0
    std_patterns=[re.compile(r"\bnfpa[\s-]*"+re.escape(s)+r"(?![\w\d])",re.I) for s in standards]
    term_patterns={x:re.compile(r'\b'+re.escape(x)+r's?\b') for x in terms}
    for r in evidence_pages(corpus,code):
        book=r["code"]
        if explicit and code is None and book not in explicit: continue
        scanned+=1
        text=r["text"]
        # Guidance content is image based: rank only manually assigned TOC topics, not corrupt text.
        guidance=book=="EDU"
        if guidance:
            if refs or standards: continue
            if code!="EDU" and "educational" not in phrases and "educational" not in q and "education" not in q: continue
            searchable=r.get("topic_hint","")+" educational school مباني التعليم"
        else: searchable=text
        t=normalized(searchable)
        hits=[x for x,p in term_patterns.items() if p.search(t)]
        anchors=[(ref,reference_anchor(ref,text,label)) for ref in refs]
        anchors=[(ref,m) for ref,m in anchors if m]
        stdhits=[s for s,p in zip(standards,std_patterns) if p.search(t)]
        if refs and not anchors: continue
        if standards and not stdhits: continue
        if not refs and not standards and not hits: continue
        if not refs and not standards and len(terms)>1 and len(hits)<2 and not any(p in t for p in phrases): continue
        score=50*len(anchors)+4*len(hits)+8*sum(p in t for p in phrases)+15*len(stdhits)
        score+=8*sum(p in q and p in t for p in WORDS if p not in phrases)
        score+=sum(min(5,len(term_patterns[x].findall(t)))*0.2 for x in hits)
        kind=r.get("page_kind","")
        if kind in ("CONTENTS","INDEX"): score-=30
        if kind=="BIBLIOGRAPHY": score-=15
        if standards and kind=="REFERENCED_STANDARDS": score+=40
        if guidance: score-=8
        if not code and not explicit:
            if book=="401" and any(x in q or x in phrases for x in ("emergency lighting","safety services","earthing","short circuit","emergency power","electrical","overcurrent","cable")): score+=6
            if book=="501" and any(x in q or x in phrases for x in ("ventilation","fire damper","smoke damper","duct","refrigerant","mechanical","kitchen hood","commercial cooking","exhaust")): score+=6
            if book in ("201","801") and any(x in q or x in phrases for x in ("means of egress","sprinkler","smoke control","fire alarm","educational","fire resistance")): score+=3
        if r.get("printed_page") is not None: score+=0.25
        if label and "TABLES AND FIGURES OF" in text[:250].upper(): score+=30
        if ("occupant load" in phrases or "occupant load" in q) and reference_anchor("1004.5",text,"table"): score+=35
        rows.append((score,r,anchors,hits,stdhits))
    rows.sort(key=lambda x:(-x[0],x[1]["code"],x[1]["original_pdf_page"]))
    out=[]
    for score,r,anchors,hits,stdhits in rows[:limit]:
        text=r["text"]; guidance=r["code"]=="EDU"
        if anchors: center=anchors[0][1].start()
        elif stdhits:
            m=std_patterns[standards.index(stdhits[0])].search(text); center=m.start() if m else 0
        else:
            m=re.search(r'\b(?:'+'|'.join(map(re.escape,hits))+r')\b',text,re.I) if hits else None
            center=m.start() if m else 0
        start=max(0,center-250); end=min(len(text),start+2600)
        out.append({**{k:v for k,v in r.items() if k!="text"},
                    "excerpt":r.get("topic_hint","") if guidance else text[start:end],
                    "excerpt_start":None if guidance else start,
                    "exact_reference_anchors":[ref for ref,m in anchors],"matched_terms":hits,
                    "matched_standard_mentions":["NFPA "+s.upper() for s in stdhits],
                    "evidence_status":"GUIDE_TOPIC_ONLY_VISUAL_REVIEW_REQUIRED" if guidance else "USER_SUPPLIED_PDF_TEXT_EXTRACTION",
                    "score":round(score,2)})
    return {"status":"RESULTS" if out else ("NO_MATCH" if scanned else "CORPUS_NOT_AVAILABLE"),
            "pages_searched":scanned,"code_filter":code,"references":refs,"results":out,
            "warning":"Candidates only. CC mixes provisions and commentary; CR may include normative/informative annexes. Inspect original tables, figures, exceptions and adjacent pages. NFPA mentions are not NFPA originals. EDU is 2022 guidance only; image review required. ENGINEER_REVIEW_REQUIRED."}

def standard_catalog(standard,corpus=DEFAULT):
    """Read candidate edition rows in SBC NFPA reference tables. Not NFPA text."""
    m=re.fullmatch(r"(?:NFPA[\s-]*)?(\d{1,4}[A-Z]?)",str(standard).strip(),re.I)
    if not m: raise ValueError("Use a single NFPA standard number")
    n=m[1].upper()
    # These page ranges were inspected for the organization header and
    # continuation in the supplied full 2024 PDFs; do not apply to other files.
    ranges={"201":(2106,2109),"801":(1916,1920),"501":(675,676)}
    end_headers={"201":"PCI","801":"SBC","501":"NSF"}
    results=[]
    for c,(a,b) in ranges.items():
        for r in evidence_pages(corpus,c):
            if not a<=r["original_pdf_page"]<=b or r.get("page_kind")!="REFERENCED_STANDARDS": continue
            if not r.get("source_file","").startswith("SBC "+c+" 2024 - "): continue
            t=r["text"]
            if r["original_pdf_page"]==a or (c=="501" and r["original_pdf_page"]==b):
                header=re.search(r"(?m)^[ \t]*NFPA[ \t]*$",t)
                if not header: continue
                t=t[header.end():]
            if r["original_pdf_page"]==b:
                end_header=re.search(r"(?m)^[ \t]*"+end_headers[c]+r"[ \t]*$",t)
                if not end_header: continue
                t=t[:end_header.start()]
            # Match a table reference-number row, not ordinary in-text references.
            for row in re.finditer(r"(?im)^[ \t]*0*"+re.escape(n)+r"[ \t]*[—–‒-][ \t]*(\d{4}|\d{2})[ \t]*(?:\r?\n|$)",t):
                y=row[1]; year=int(y) if len(y)==4 else (2000+int(y) if int(y)<50 else 1900+int(y))
                next_row=re.search(r"(?m)^[ \t]*\d{1,4}[A-Z]?[ \t]*[—–‒-][ \t]*(?:\d{4}|\d{2})[ \t]*$",t[row.end():])
                end=row.end()+next_row.start() if next_row else len(t)
                results.append({**{k:v for k,v in r.items() if k!="text"},"standard":"NFPA "+n,
                    "listed_edition_candidate":year,"edition_as_printed":y,
                    "excerpt":t[row.start():min(end,row.end()+1000)].strip(),
                    "evidence_status":"SBC_REFERENCE_TABLE_ROW_CANDIDATE"})
    return {"status":"RESULTS" if results else "NO_MATCH","standard":"NFPA "+n,
            "edition_conflict":len({x["listed_edition_candidate"] for x in results})>1,
            "results":results,"warning":"Candidate rows from supplied SBC reference tables, not NFPA full text. Verify each original row, adopted provision, applicability and AHJ; do not choose an edition automatically."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("query",nargs="?"); p.add_argument("--code",choices=CODES); p.add_argument("--limit",type=int,default=5)
    p.add_argument("--corpus",type=Path,default=DEFAULT); p.add_argument("--output",type=Path)
    p.add_argument("--page",type=int);p.add_argument("--adjacent",type=int,default=0)
    p.add_argument("--standard",help="NFPA standard number for referenced-edition candidates")
    args=p.parse_args()
    if args.standard is not None:
        result=standard_catalog(args.standard,args.corpus)
    elif args.page is not None:
        if not args.code: p.error("--page requires --code")
        result=page(args.code,args.page,args.corpus,args.adjacent)
    else:
        if not args.query: p.error("query required")
        result=search(args.query,args.code,args.limit,args.corpus)
    value=json.dumps(result,ensure_ascii=False,indent=2)
    if args.output: args.output.write_text(value,encoding="utf8")
    else: print(value)
if __name__=="__main__": main()
