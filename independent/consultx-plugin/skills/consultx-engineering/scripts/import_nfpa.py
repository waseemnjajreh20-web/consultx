"""Import authorized NFPA PDFs into a private page corpus. No network or OCR.
Image-only 72 uses a visual TOC locator, never invented clause text.
"""
import argparse, hashlib, json, re, subprocess
from pathlib import Path
from import_pdfs import text_digest
SOURCES = {
 "13": (2022,"NFPA 13-2022.pdf","Sprinkler systems"),
 "20": (2025,"NFPA 20 - 2025.pdf","Stationary fire pumps"),
 "22": (2018,"NFPA 22 (2018).pdf","Private fire water tanks"),
 "30": (2018,"NFPA 30-18.pdf","Flammable and combustible liquids"),
 "30A": (2018,"NFPA 30A-18.pdf","Fuel dispensing and repair garages"),
 "34": (2018,"NFPA 34 (2018).pdf","Dipping, coating and printing"),
 "37": (2018,"NFPA 37-18.pdf","Stationary engines and gas turbines"),
 "51": (2018,"NFPA 51-18.pdf","Oxygen-fuel gas systems"),
 "72": (2022,"NFPA_72_2022_National_Fire_Alarm_&_Signalling_Code_unlocked.pdf","Fire alarm and signaling"),
 "101": (2024,"NFPA 101-2024.pdf","Life safety"),
}
ADDITIONAL_EDITIONS = [('170', 2018, 'NFPA 170-18.pdf', 'Fire safety and emergency symbols'), ('2', 2020, 'NFPA 2-2020.pdf', 'Hydrogen technologies'), ('72', 2019, 'NFPA 72 _2019_.pdf', 'Fire alarm and signaling'), ('16', 2019, 'NFPA 16 _2019_.pdf', 'Foam-water systems'), ('11', 2021, 'NFPA 11-2021.pdf', 'Low-, medium-, and high-expansion foam'), ('13', 2019, 'NFPA 13 _2019_.pdf', 'Sprinkler systems')]
# Number-keyed catalog used for link discovery, not edition selection.
for n,y,name,title in ADDITIONAL_EDITIONS:
    SOURCES.setdefault(n,(y,name,title))
EDITIONS = sorted({(n,y,name,title) for n,(y,name,title) in SOURCES.items()} | set(ADDITIONAL_EDITIONS))
# Upstream printed-page locators attributed to TOC PDF pages 21–22 of the
# pinned NFPA 72 2022 scan; not reverified in this release. Navigation hints only.
TOC72=[
 (20,"1","Administration"),(21,"2","Referenced publications"),
 (22,"3","Definitions"),(39,"7","Documentation"),(74,"10","Fundamentals"),
 (83,"11","Cybersecurity"),(83,"12","Circuits and pathways"),
 (86,"14","Inspection testing and maintenance"),(103,"17","Initiating devices smoke heat detectors"),
 (117,"18","Notification appliances audible visual"),
 (126,"21","Emergency control function interfaces HVAC elevators doors"),
 (131,"23","Protected premises alarm and signaling systems"),
 (142,"24","Emergency communications voice alarm systems"),
 (156,"26","Supervising station alarm systems"),
 (171,"27","Public emergency alarm reporting systems"),
 (183,"29","Household signaling and single multiple station alarms"),
 (192,"A","Explanatory material"),(328,"B","Automatic fire detector spacing guide"),
 (370,"C","System performance and design guide"),(371,"D","Speech intelligibility"),
 (381,"E","Sample adopting ordinance"),(382,"F","Wiring diagrams and testing"),
 (390,"G","Emergency communication strategies"),(395,"H","Carbon monoxide"),
 (396,"I","Color coded tagging"),(399,"J","Cybersecurity guidelines"),
 (400,"K","Informational references"),(408,"Index","Index")]
# Upstream body-page locators; not reverified here and not normative evidence.
BODY_START={"13":22,"20":11,"22":9,"30":16,"30A":9,"34":11,"37":9,"51":7,"101":30}
# Upstream selected subsection locators; visual review remains required.
TOC72_SECTIONS={
 "7.3":(39,"Design layout documentation"),"7.4":(40,"Shop drawings"),
 "10.6":(76,"Power supplies"),"10.18":(82,"Annunciation zoning"),
 "12.3":(84,"Pathway class designations"),"12.4":(85,"Pathway survivability"),
 "14.3":(87,"Inspection"),"14.4":(87,"Testing"),"14.5":(103,"Maintenance"),
 "17.5":(104,"Requirements for smoke and heat detectors"),
 "17.6":(105,"Heat sensing fire detectors"),"17.7":(106,"Smoke sensing fire detectors"),
 "17.13":(116,"Sprinkler waterflow alarm initiating devices"),
 "17.15":(116,"Manually actuated alarm initiating devices"),
 "18.4":(118,"Audible characteristics"),"18.5":(121,"Visual characteristics public mode"),
 "18.6":(125,"Visual characteristics private mode"),
 "21.3":(127,"Elevator phase I emergency recall"),"21.7":(130,"HVAC systems"),
 "21.9":(130,"Door and shutter release"),"21.10":(130,"Electrically locked doors"),
 "23.8":(134,"System requirements"),"23.9":(139,"In building emergency voice alarm communications"),
 "23.11":(139,"Suppression system actuation"),"24.4":(145,"In building fire emergency voice alarm communications"),
 "29.8":(185,"Detection and notification"),"29.9":(185,"Power supplies"),
}
# Upstream-attested PDF ordinal mapping for the above TOC targets only.
# The supplied scan changes offset after the inspection/testing chapters.
SCAN72_SHA256="141177cf5b26fbc3e81d37de47b8681f2c43092d8c0548a1383e9d6f6d56f40d"
TOC72_PDF_ORDINAL={p:p+(3 if p<=87 else 4) for p in
    sorted({r[0] for r in TOC72}|{r[0] for r in TOC72_SECTIONS.values()})}
def digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()
def page_label(n,text):
    for line in text.splitlines()[:12]:
        line=re.sub(r"\s+","",line)
        m=re.fullmatch(re.escape(n)+r"[-–—](\d{1,4})",line,re.I)
        if m: return n+"-"+m[1]
    return None
def build(src,dest,only=None):
    import fitz
    src,dest=Path(src),Path(dest)
    dest.mkdir(parents=True,exist_ok=True)
    audit=[]
    for n,year,name,title in EDITIONS:
        if only is not None and (n,year) not in only: continue
        p=src/name
        if not p.exists(): continue
        h=digest(p)
        with fitz.open(p) as doc:
            # Poppler restores word reading order in PDFs with individually positioned glyphs.
            texts=None
            if (n,year) in (("13",2022),("20",2025),("101",2024),("2",2020),("11",2021)):
                try:
                    raw=subprocess.run(["pdftotext","-enc","UTF-8",str(p),"-"],check=True,capture_output=True,timeout=120).stdout.decode("utf8")
                    arr=raw.split("\f")
                    if len(arr)==len(doc)+1 and not arr[-1].strip(): texts=arr[:-1]
                    elif len(arr)==len(doc): texts=arr
                except (FileNotFoundError,subprocess.SubprocessError): pass
            stats={"page_count":len(doc),"nonempty_text_pages":0,"searchable_text_pages":0,"image_or_sparse_pages":0,"printed_labels_detected":0}
            with (dest/f"NFPA{n}-{year}.jsonl").open("w",encoding="utf8") as w:
                for i,pg in enumerate(doc):
                    text=texts[i] if texts is not None else pg.get_text()
                    count=len(re.sub(r"\s","",text))
                    if count: stats["nonempty_text_pages"]+=1
                    sparse=count<100
                    if sparse: stats["image_or_sparse_pages"]+=1
                    else: stats["searchable_text_pages"]+=1
                    label=page_label(n,text)
                    if n=="72" and year==2022 and h==SCAN72_SHA256:
                        inverse={v:k for k,v in TOC72_PDF_ORDINAL.items()}
                        if i+1 in inverse:label="72-"+str(inverse[i+1])
                    if label:stats["printed_labels_detected"]+=1
                    kind="BODY_OR_FRONT_MATTER"
                    head=" ".join(text[:250].upper().split())
                    if re.search(r"\b(?:CONTENTS|TABLE OF CONTENTS)\b",head):kind="CONTENTS"
                    elif re.search(r"\bANNEX\s+[A-Z]\b",head):kind="ANNEX_CANDIDATE"
                    elif re.search(r"\bINDEX\b",head):kind="INDEX_CANDIDATE"
                    if i+1<(BODY_START.get(n,4) if (n,year) not in {(x[0],x[1]) for x in ADDITIONAL_EDITIONS} else 4):kind="FRONT_MATTER"
                    quality="EXTRACTED_TEXT_VISUAL_VERIFICATION_REQUIRED" if not sparse else "IMAGE_OR_SPARSE_TEXT_REVIEW_REQUIRED"
                    if n=="72" and year==2022 and sparse: quality="IMAGE_ONLY_VISUAL_REVIEW_REQUIRED";kind="IMAGE_ONLY"
                    row=dict(family="NFPA",standard=n,edition=year,source_file=name,source_sha256=h,
                             pdf_page=i+1,printed_page=label,printed_page_basis=("UPSTREAM_ATTESTED_HEADER_NOT_REVERIFIED" if n=="72" and year==2022 and h==SCAN72_SHA256 and label else "EXTRACTED_HEADER" if label else "UNKNOWN"),
                             text_quality=quality,page_kind=kind,text=text,text_sha256=text_digest(text),
                             authority_status="UNCLASSIFIED_OR_ANNEX_VISUAL_REVIEW_REQUIRED",
                             extraction_method="POPPLER" if texts is not None else "PYMUPDF")
                    w.write(json.dumps(row,ensure_ascii=False)+"\n")
            audit.append(dict(standard=n,edition=year,file=name,title=title,sha256=h,**stats,
                              extraction_method="POPPLER" if texts is not None else "PYMUPDF",
                              status="IMAGE_ONLY" if n=="72" and not stats["searchable_text_pages"] else "PAGE_TEXT_UNVERIFIED"))
    return audit
if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("input",type=Path);a.add_argument("output",type=Path);a.add_argument("--audit",type=Path)
    x=a.parse_args();result=build(x.input,x.output)
    s=json.dumps(result,ensure_ascii=False,indent=2)
    if x.audit:x.audit.write_text(s,encoding="utf8")
    else:print(s)
