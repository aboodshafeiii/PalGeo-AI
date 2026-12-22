"""Citation-preserving bilingual lexical retrieval with explicit scope filtering."""
import json
import re
import unicodedata
from collections import Counter
from math import log
from gis import DATA

ALIASES = {
    "مدرسة":"school","مدارس":"school","المدارس":"school","schools":"school",
    "عيادة":"clinic","عيادات":"clinic","العيادات":"clinic","clinics":"clinic",
    "سكن":"residential","سكني":"residential","السكني":"residential",
    "تجاري":"commercial","التجاري":"commercial","حدائق":"parks","الحدائق":"parks",
    "ب":"b","ج":"c","جـ":"c","المخطط":"plan","متنزهات":"parks","park":"parks",
}
STOP = {"the","what","for","in","a","is","of","and","at","does","this","شو","ما","في","هل","من","هذا","عن"}

def tokens(text):
    text = unicodedata.normalize("NFKC",text).casefold()
    text = re.sub(r"[\u064b-\u065f\u0670ـ]","",text)
    text = text.translate(str.maketrans("أإآى","اااي"))
    return [ALIASES.get(t,t) for t in re.findall(r"[^\W_]+",text) if t not in STOP]

def search(query, municipality="Ramallah", plan=None, include_context=False):
    path = DATA / "planning_index.json"
    if not path.is_file():
        return []
    terms = set(tokens(query))
    if not terms or terms <= {"plan","requirements","تصنيف","غير","معروف","شروط","لهذا","غامض"}:
        return []
    specific = {"residential","b"} <= terms
    candidates = []
    for row in json.loads(path.read_text(encoding="utf-8-sig")):
        context = row.get("scope") == "national_context"
        if context:
            if not include_context or municipality not in {"Ramallah","Al Bireh","Palestine"}:
                continue
        elif row["municipality"] != municipality or (plan and row["plan"] != plan):
            continue
        document = Counter(tokens(" ".join(row.get(k,"") for k in ("text","text_ar","keywords"))))
        if specific and not ({"residential","b"} <= document.keys() or
                             row.get("designation") in {"Residential B","سكن ب"}):
            continue
        candidates.append((row,document))
    scores = []
    for row,document in candidates:
        score = sum(log(1+(len(candidates)+1)/(1+sum(t in doc for _,doc in candidates)))
                    * min(document[t],3) for t in terms & document.keys())
        if score:
            scores.append((score,row))
    return [row for _,row in sorted(scores,key=lambda p:p[0],reverse=True)[:4]]
