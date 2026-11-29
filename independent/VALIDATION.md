# ConsultX Engineering v1.3.0 — engineering validation

Validation date: 2026-11-28 UTC. Scope: the independent edition.
Status: **public runtime prerelease; private knowledge acceptance pending**.
`ENGINEER_REVIEW_REQUIRED`; generated designs are `NOT_APPROVED`.

## A. Reference and release basis

The supplied overlay was integrated beside the existing application, based on
`3cea0bd481df64e95d411f96125297255fde503b`. Changes affect the independent plugin,
marketplace, CI and a README link. The original source register is preserved
byte-for-byte with SHA-256
`c766c1e828c3368444bea7f6296bf6c78ff60f6af54d24d4fcce90e60846b38e`.

Only the GitHub overlay was uploaded. None of the 23 original documents or the
private knowledge database was available. Historical `references/validation.json`
is explicitly labelled an upstream attestation, excluded from public packaging,
and cannot establish current source completeness.

## B. التحقق من المصادر والسلطة

تم الحفاظ على بيانات المصادر والإصدارات. السجل يصف 23 مصدرًا؛ الملفات الأصلية
وقاعدة المعرفة الخاصة غير مرفقة. عدد المصادر المتحقق منها هنا هو صفر. لا توجد
شهادة اكتمال للمكتبة ولا تحقق جديد من صفحاتها أو اقتباساتها.

يبقى SBC المرجع الأساسي. يُحظر NFPA افتراضيًا، ولا يُفتح إلا بطلب مستخدم صريح
أو إحالة معيارية من SBC راجعها مختص، مع ربطها بالنص والصفحة والبصمات والإصدار
والنطاق. لا تُستبدل طبعة أحدث تلقائيًا. النص التفسيري والمراجع المساندة لا تُرفع
إلى مرتبة المتطلبات الملزمة. جميع الاستنتاجات التنظيمية تتطلب
`ENGINEER_REVIEW_REQUIRED`.

## C. Implemented checks and findings

Current executed results are recorded in `validation-results.json`. Tests use
original synthetic text, PDFs and geometry. They cover bilingual retrieval,
sections/tables/figures/exceptions, cross-references, FTS5, exact editions,
authorization, quote/hash tampering, stale indexes, source re-extraction and
coverage, calculations, hydraulic continuity, exports and archive boundaries.

The public ZIP contains skills, scripts, original examples, notices and metadata.
It contains no original PDFs, extracted page library, SQLite database, credentials
or dependency installation directories. Each ZIP member has a recorded SHA-256;
the archive is reproducible. Missing or invalid sources prevent a private build.
No private knowledge archive has been published to GitHub or CI artifacts.

## D. Numerical and export verification

The core tree model is a fixed-demand Hazen–Williams estimate. WNTR executes
EPANET 2.2 independently on a single pipe and symmetric loop. Exact benchmark
results and tolerances are in [INTEGRATIONS.md](INTEGRATIONS.md). EPANET uses
diameter exponent 4.871; the preliminary core formula uses rounded 4.87. The
small difference is documented instead of hidden by changing tolerances.

IFC4 is reopened with IfcOpenShell and units, placements and counts checked;
DXF is independently audited with ezdxf; GLB is reopened with Trimesh and bounds
checked. IFC proxies remain conceptual, with no verified MEP connectivity.
Shapely measures explicit geometry. PyMuPDF reads synthetic PDFs and Tesseract
performs English OCR. Three.js is tested under Node; browser/WebGL interaction
is untested. OpenConstructionDesign acceptance is recorded in [OCD.md](OCD.md).

## E. Security, compatibility and installation evidence

The existing web application builds. Its baseline ESLint reports 234 errors
and 22 warnings. Existing Vitest has 171 passing tests, two failed source-label
expectations and three suites importing missing legacy utility modules. These
pre-existing conditions are recorded without changing the web application's code.

Static and dependency-audit results are in `validation-results.json`. PyMuPDF
1.26.6 was rejected after CVE-2026-3029 was detected and upgraded before release.
Reviewed low-severity subprocess findings use argument lists, explicit executable
selection and bounded execution, without shell interpolation.

The manifest is checked against Agent Plugins 1.0 and OpenAI metadata constraints.
Real Codex marketplace add/install succeeded and v1.3.0 was enabled. This differs
from a new ChatGPT conversation invocation or public directory review. Hosted
GitHub Actions results are recorded separately; static workflow validation alone
does not establish that hosted workflows ran.

## F. Release limitations and review

- **Private Knowledge Edition blocked:** its package was not uploaded. Actual
  23-document hashes, page counts and retrieval acceptance remain pending.
- Fresh ChatGPT conversation invocation and public directory review are not
  certified by local tests. Account archive acceptance is a separate result.
- Arabic OCR data is absent; only English OCR was tested.
- FDS, Smokeview and CFAST are unavailable; no fire/smoke simulation was run.
- No paid service, subscription, shared token or live building control was
  activated. No mandatory local Desktop Executor is declared.
- Software verification is not engineering approval, an AHJ decision or whole
  project compliance. `ENGINEER_REVIEW_REQUIRED`.
