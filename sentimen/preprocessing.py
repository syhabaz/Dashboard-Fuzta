"""
preprocessing.py
================
Pembersihan teks ulasan mentah -> teks bersih yang dimasukkan ke model. Satu-satunya tempat logika preprocessing.

Alur satu ulasan (TextPreprocessor.classic):
  teks mentah -> unescape HTML -> lowercase -> hapus URL & mention -> emoji menjadi token `emo_<nama>`
  -> hapus tanda baca -> huruf berulang dipendekkan ("enaaak" -> "enak") -> kamus slang -> negasi (gak/nggak/tdk) -> "tidak"
Kamus slang dan pengaturan dibaca dari artifacts/preprocessor.json (hasil AS0). JANGAN diubah tanpa melatih ulang model:
model dilatih pada teks hasil fungsi ini, sehingga perubahan sekecil apa pun menggeser prediksi.

Dependensi: paket `emoji` (wajib; tanpa itu hasil berbeda dari saat training).
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

try:
    import emoji as _emoji
except ImportError:  # emoji wajib agar hasil preprocessing sama dengan saat training
    _emoji = None

__all__ = ["TextPreprocessor"]

# =============================================================================
# 1. PREPROCESSING (salinan logika notebook lama, Bagian 4; jangan diubah tanpa melatih ulang)
# =============================================================================
NEGATION_WORDS = {
    "tidak", "bukan", "belum", "kurang", "tak", "jangan", "tanpa",
    "nggak", "gak", "ga", "enggak", "engga", "ngga", "tdk", "gk", "gaisa", "gkada",
    "not", "no", "never", "dont", "doesnt", "didnt", "isnt", "wasnt", "cant", "wont", "without",
}
NEGATION_TO_TIDAK = {"nggak", "gak", "ga", "enggak", "engga", "ngga", "tdk", "gk"}

ENGLISH_COMMON = set(
    "a an the is are was were be been am i you he she it we they me my your his her its our their this that these those "
    "and or but if so to of in on at by for with from as not no yes up out over very too just also than then there here "
    "what which who how when where why all any some more most much many such own same other good bad nice great best worst "
    "love like hate want need get got make made go went come take give say see know think look use find tell ask work feel "
    "try leave call do does did have has had will would can could should may might must "
    "worth recommended recommend helpful helpfull amaze underestimate overall minus plus flat juicy cheesy cheesepull "
    "crunchy crispy soggy burnt scam scammed promo portion tiny tinny curious exact hidden gem repeat order review reviews "
    "takeaway dine delivery driver size small medium large thin thick slice slices box packaging cold warm hot fresh stale "
    "clean dirty fast slow late missing incomplete wrong sweet salty dry oily".split()
)
JAVANESE_COMMON = set(
    "ora ono ana wis wes durung iki iku kuwi sing kang karo lan nang neng ning kok wae ae mung nggih inggih sampun mboten boten "
    "kula kulo kowe koe awak dewe opo piye pripun tenan tenanan regane rego jan yo rek cak cuy bestie meneh pisan pol ra ndak "
    "ngene ngono koyok koyo larang panggah soale kog apek kemahalan".split()
)
MENU_TERMS = set(
    "pizza pizzas pepperoni mozzarella mozarella margherita margarita supreme hawaiian meatlovers beef chicken cheese keju "
    "sosis smoked topping toping crust dough pasta spaghetti lasagna burger fries garlic bread soda tuna jamur paprika sambal saus "
    "cheesy crispy stuffed chilli chili sauce mayo herb herbs oregano parsley pepper corn mushroom".split()
)
PROTECTED_WORDS = NEGATION_WORDS | ENGLISH_COMMON | JAVANESE_COMMON | MENU_TERMS


class TextPreprocessor:
    """Pembersihan teks ulasan.

    - classic(text): dipakai SEMUA model (TF-IDF, Naive Bayes, BiLSTM, TextCNN).
      lowercase, hapus URL/mention, emoji -> token `emo_*`, hapus tanda baca,
      huruf berulang dipendekkan, normalisasi slang (kamus alay), negasi diseragamkan ke "tidak".
    - light(text): pembersihan ringan (tanda baca dipertahankan). Hanya dipakai di AS0
      untuk filter kualitas data agar identik dengan run lama; tidak dipakai model.
    """
    EMO_L, EMO_R = "⟦", "⟧"
    URL_RE = re.compile(r"(https?://\S+|www\.\S+)", re.IGNORECASE)
    MENTION_RE = re.compile(r"@[\w.]+")
    HASHTAG_RE = re.compile(r"#(\w+)")
    EMO_DUP_RE = re.compile(r"(⟦[^⟧]+⟧)(?:\s*\1){2,}")
    EMO_TAG_RE = re.compile("⟦(.+?)⟧")
    NON_WORD_RE = re.compile(r"[^\w\s]")
    REPEAT_RE = re.compile(r"([^\W\d_])\1{2,}")
    SPACE_RE = re.compile(r"\s+")

    def __init__(self, slang_map=None, emoji_lang="id", collapse_repeats=True, extra_protected=None):
        if _emoji is None:   # tanpa emoji, hasil preprocessing berbeda dari saat training -> hentikan, jangan diam-diam
            raise ImportError("Paket 'emoji' wajib terpasang agar preprocessing sama dengan saat training. "
                              "Jalankan: pip install emoji (versi: lihat artifacts/versions.json)")
        self.slang_map = dict(slang_map or {})
        self.emoji_lang = emoji_lang
        self.collapse_repeats = collapse_repeats
        self.protected = set(PROTECTED_WORDS) | set(extra_protected or [])

    def _demojize(self, text):
        if _emoji is None:
            return text
        try:
            return _emoji.demojize(text, language=self.emoji_lang, delimiters=(self.EMO_L, self.EMO_R))
        except Exception:
            return _emoji.demojize(text, delimiters=(self.EMO_L, self.EMO_R))

    def clean(self, text, variant="classic"):
        t = html.unescape("" if text is None else str(text)).lower()
        t = self.URL_RE.sub(" ", t)
        t = self.MENTION_RE.sub(" ", t)
        t = self.HASHTAG_RE.sub(r" \1 ", t)
        t = self._demojize(t)
        t = self.EMO_DUP_RE.sub(r"\1 \1", t)
        if variant == "classic":
            t = self.EMO_TAG_RE.sub(lambda m: " emo_" + re.sub(r"\W+", "_", m.group(1)).strip("_") + " ", t)
        else:
            t = self.EMO_TAG_RE.sub(lambda m: " " + re.sub(r"[_\-]+", " ", m.group(1)) + " ", t)
        t = t.replace("'", "").replace("’", "")
        if variant == "classic":
            t = self.NON_WORD_RE.sub(" ", t)
        else:
            t = re.sub(r"!{2,}", "!", t)
            t = re.sub(r"\?{2,}", "?", t)
            t = re.sub(r"\.{3,}", "...", t)
        if self.collapse_repeats:
            t = self.REPEAT_RE.sub(r"\1", t)
        return self.SPACE_RE.sub(" ", t).strip()

    def normalize_slang(self, text):
        out = []
        for tok in text.split():
            if tok in NEGATION_TO_TIDAK:
                out.append("tidak")
            elif tok.startswith("emo_") or tok in self.protected or tok.isdigit():
                out.append(tok)
            else:
                mapped = self.slang_map.get(tok, tok)
                out.append("tidak" if mapped in NEGATION_TO_TIDAK else mapped)
        return " ".join(out)

    def classic(self, text):
        return self.normalize_slang(self.clean(text, "classic"))

    def light(self, text):
        return self.clean(text, "light")

    def __call__(self, text):
        return self.classic(text)

    @staticmethod
    def has_negation(text):
        return any(tok in NEGATION_WORDS for tok in text.split())

    def to_dict(self):
        return {"version": 2, "emoji_lang": self.emoji_lang, "collapse_repeats": self.collapse_repeats,
                "extra_protected": sorted(self.protected - PROTECTED_WORDS), "slang_map": self.slang_map}

    def save(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path):
        cfg = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(slang_map=cfg["slang_map"], emoji_lang=cfg["emoji_lang"],
                   collapse_repeats=cfg["collapse_repeats"], extra_protected=cfg.get("extra_protected"))


