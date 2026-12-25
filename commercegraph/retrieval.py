"""Hybrid lexical and character TF-IDF retrieval, deterministic reranking."""
import re, unicodedata, math
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel
SYNONYMS={"present":"gift","gifts":"gift","mugs":"mug","cups":"cup","jewellery":"jewelry","xmas":"christmas","colour":"color","candleholder":"candle holder"}
def normalize(s):
    s=unicodedata.normalize("NFKC",s).casefold()
    return " ".join(SYNONYMS.get(w,w) for w in re.findall(r"[^\W_]+",s,flags=re.UNICODE))
def query_features(query,title):
    a,b=set(normalize(query).split()),set(normalize(title).split())
    overlap=len(a&b)/max(1,len(a))
    jaccard=len(a&b)/max(1,len(a|b))
    return [overlap,jaccard,float(normalize(query) in normalize(title))]
class HybridIndex:
    def __init__(self,products):
        self.products=products
        if not products: return
        self.words=TfidfVectorizer(ngram_range=(1,2), token_pattern=r"(?u)\b\w+\b",sublinear_tf=True)
        self.chars=TfidfVectorizer(analyzer="char_wb",ngram_range=(2,4),min_df=1,sublinear_tf=True)
        texts=[normalize(p["title"]) or p["id"] for p in products]
        self.w=self.words.fit_transform(texts); self.c=self.chars.fit_transform(texts)
    def search(self,q,k=100):
        if not self.products or not normalize(q): return []
        q=normalize(q)
        lex=linear_kernel(self.words.transform([q]),self.w).ravel()
        chars=linear_kernel(self.chars.transform([q]),self.c).ravel()
        combo=.67*lex+.33*chars
        # Prevent accidental single-character matches from looking relevant.
        ids=np.argsort(-combo,kind="stable")[:k]
        return [(self.products[int(i)],float(combo[i]),float(lex[i]),float(chars[i])) for i in ids if combo[i]>=.06 and (lex[i]>0 or chars[i]>=.22)]
