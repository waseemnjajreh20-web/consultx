"""Build a private SBC-to-NFPA candidate link index from imported SBC pages."""
import argparse,json
from pathlib import Path
from reference_router import build_links,DEFAULT,INDEX_NAME
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--corpus",type=Path,default=DEFAULT)
    p.add_argument("--edition",default="2024",help="Exact SBC edition; automatic reference-table mapping exists for original 2024 files only")
    a=p.parse_args()
    result=build_links(a.corpus,a.edition)
    if not result["direct_referral_candidates"]:raise SystemExit("No direct candidates; verify imported corpus.")
    out=a.corpus/INDEX_NAME
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    print(f"{len(result['direct_referral_candidates'])} candidate links: {out}")
