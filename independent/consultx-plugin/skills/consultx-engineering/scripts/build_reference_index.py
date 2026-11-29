"""Build a private SBC-to-NFPA candidate link index from imported SBC pages."""
import argparse,json
from pathlib import Path
from reference_router import build_links,DEFAULT,INDEX_NAME
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--corpus",type=Path,default=DEFAULT)
    a=p.parse_args()
    result=build_links(a.corpus)
    if not result["direct_referral_candidates"]:raise SystemExit("No direct candidates; verify imported corpus.")
    out=a.corpus/INDEX_NAME
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    print(f"{len(result['direct_referral_candidates'])} candidate links: {out}")
