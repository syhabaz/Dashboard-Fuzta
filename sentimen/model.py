"""
model.py
========
Memuat artefak model final (ensemble voting tanpa Transformer) lalu memprediksi teks ulasan mentah.

Interface untuk backend:
    from model import predict_sentiment, predict_batch
    predict_sentiment("Pizzanya enak, kejunya melimpah!")

Artefak dibaca dari folder `artifacts/` di sebelah file ini, atau dari env SENTIMENT_ARTIFACT_DIR.
Model dimuat SATU kali (lazy, thread-safe). Tidak ada training saat deployment.
Preprocessing ada di preprocessing.py; API HTTP ada di main.py.
"""
from __future__ import annotations

import json
import os
import threading
import warnings
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

import numpy as np

from preprocessing import TextPreprocessor

__all__ = [
    "LABELS", "TextPreprocessor", "SentimentModel", "InvalidTextError",
    "predict_sentiment", "predict_batch", "get_model", "combine_member_probs",
]

# Urutan kelas TIDAK boleh diubah: indeks 0/1/2 dipakai oleh semua artefak.
LABELS: List[str] = ["negative", "neutral", "positive"]
LABEL2ID: Dict[str, int] = {l: i for i, l in enumerate(LABELS)}

DEFAULT_ARTIFACT_DIR = Path(os.environ.get("SENTIMENT_ARTIFACT_DIR", Path(__file__).resolve().parent / "artifacts"))
MAX_INPUT_CHARS = 5000          # teks lebih panjang dipotong (ulasan normal jauh di bawah ini)
PAD_ID, UNK_ID = 0, 1
# Versi arsitektur neural. Dinaikkan bila forward() berubah sehingga bobot lama tidak lagi cocok.
# textcnn v2: padding di-mask sebelum max-pool (v1 bergantung pada isi batch).
ARCH_VERSIONS: Dict[str, int] = {"bilstm": 1, "textcnn": 2}


class InvalidTextError(ValueError):
    """Input bukan teks, kosong, atau tidak menyisakan kata setelah dibersihkan."""


# =============================================================================
# 2. ARSITEKTUR DEEP LEARNING (dipakai AS1 untuk training dan di sini untuk inference)
# =============================================================================
def encode_words(text: str, stoi: Dict[str, int], max_len: int) -> List[int]:
    ids = [stoi.get(w, UNK_ID) for w in text.split()][:max_len]
    return ids if ids else [UNK_ID]


def build_torch_model(arch: str, params: Dict[str, Any]):
    """Membuat arsitektur BiLSTM / TextCNN. torch diimpor di sini agar model linear tetap jalan tanpa torch."""
    import torch
    import torch.nn as nn

    class BiLSTMClassifier(nn.Module):
        """Embedding (dilatih dari nol) -> BiLSTM -> gabungan max-pool & mean-pool -> linear. Sama dengan notebook lama."""
        def __init__(self, vocab_size, emb_dim=128, hidden=128, layers=1, dropout=0.4, n_classes=3, pad_idx=0):
            super().__init__()
            self.emb = nn.Embedding(vocab_size, emb_dim, padding_idx=pad_idx)
            self.lstm = nn.LSTM(emb_dim, hidden, num_layers=layers, batch_first=True, bidirectional=True,
                                dropout=dropout if layers > 1 else 0.0)
            self.drop = nn.Dropout(dropout)
            self.fc = nn.Linear(hidden * 4, n_classes)

        def forward(self, ids, lengths):
            x = self.drop(self.emb(ids))
            packed = nn.utils.rnn.pack_padded_sequence(x, lengths.cpu(), batch_first=True, enforce_sorted=False)
            out, _ = self.lstm(packed)
            out, _ = nn.utils.rnn.pad_packed_sequence(out, batch_first=True, total_length=ids.size(1))
            mask = (torch.arange(ids.size(1), device=ids.device)[None, :] < lengths[:, None]).unsqueeze(-1)
            max_pool = out.masked_fill(~mask, -1e9).max(1).values
            mean_pool = (out * mask).sum(1) / mask.sum(1).clamp(min=1)
            return self.fc(self.drop(torch.cat([max_pool, mean_pool], dim=1)))

    class TextCNNClassifier(nn.Module):
        """Kim (2014): embedding -> konvolusi 1D beberapa lebar kernel (pendeteksi frasa 2-5 kata) -> max-pool -> linear."""
        def __init__(self, vocab_size, emb_dim=128, n_filters=128, kernel_sizes=(2, 3, 4, 5), dropout=0.5, n_classes=3, pad_idx=0):
            super().__init__()
            self.kernel_sizes = tuple(kernel_sizes)
            self.emb = nn.Embedding(vocab_size, emb_dim, padding_idx=pad_idx)
            self.convs = nn.ModuleList([nn.Conv1d(emb_dim, n_filters, k) for k in self.kernel_sizes])
            self.drop = nn.Dropout(dropout)
            self.fc = nn.Linear(n_filters * len(self.kernel_sizes), n_classes)

        def forward(self, ids, lengths):
            if ids.size(1) < max(self.kernel_sizes):           # teks sangat pendek: tambah padding agar konvolusi valid
                ids = nn.functional.pad(ids, (0, max(self.kernel_sizes) - ids.size(1)), value=0)
            x = self.drop(self.emb(ids)).transpose(1, 2)        # (B, E, T)
            lengths = lengths.to(ids.device).clamp(min=1)
            pooled = []
            for k, conv in zip(self.kernel_sizes, self.convs):
                h = torch.relu(conv(x))                          # (B, F, T-k+1)
                # Mask: hanya jendela yang seluruhnya berisi token asli yang ikut max-pool. Tanpa ini hasil satu ulasan
                # bergantung pada panjang ulasan lain dalam batch yang sama (padding ikut dipool).
                n_valid = (lengths - k + 1).clamp(min=1)         # teks lebih pendek dari k: pakai jendela pertama
                valid = torch.arange(h.size(2), device=ids.device)[None, :] < n_valid[:, None]
                pooled.append(h.masked_fill(~valid[:, None, :], 0.0).max(dim=2).values)   # relu >= 0, jadi 0 = netral
            return self.fc(self.drop(torch.cat(pooled, dim=1)))

    arch = arch.lower()
    if arch == "bilstm":
        return BiLSTMClassifier(**params)
    if arch == "textcnn":
        return TextCNNClassifier(**params)
    raise ValueError(f"Arsitektur tidak dikenal: {arch}")


def torch_predict_proba(model, seqs: Sequence[Sequence[int]], batch_size: int = 256, device: str = "cpu") -> np.ndarray:
    """Probabilitas softmax untuk daftar urutan token id (urutan output = urutan input)."""
    import torch
    model.eval()
    order = np.argsort([len(s) for s in seqs])            # kelompokkan panjang serupa agar padding sedikit
    out = np.zeros((len(seqs), len(LABELS)), dtype=np.float32)
    with torch.no_grad():
        for s in range(0, len(order), batch_size):
            idx = order[s:s + batch_size]
            lens = [len(seqs[i]) for i in idx]
            ids = torch.full((len(idx), max(lens)), PAD_ID, dtype=torch.long)
            for r, i in enumerate(idx):
                ids[r, :lens[r]] = torch.tensor(seqs[i], dtype=torch.long)
            logits = model(ids.to(device), torch.tensor(lens, dtype=torch.long).to(device))
            out[idx] = torch.softmax(logits.float(), dim=1).cpu().numpy()
    return out


# =============================================================================
# 3. PENGGABUNGAN VOTING (dipakai AS2 untuk eksperimen dan di sini untuk deployment)
# =============================================================================
def combine_member_probs(member_probs: Sequence[np.ndarray], method: str,
                         weights: Optional[Sequence[float]] = None,
                         tie_break_order: Optional[Sequence[int]] = None) -> Dict[str, np.ndarray]:
    """Gabungkan probabilitas beberapa model.

    method:
      "single" : satu model saja (member_probs berisi 1 matriks)
      "soft"   : rata-rata (berbobot) probabilitas, kelas = argmax
      "hard"   : suara terbanyak dari prediksi masing-masing model;
                 seri diputus oleh model dengan peringkat validation tertinggi (tie_break_order)
    Return dict: pred (n,), probs (n,3) rata-rata probabilitas, confidence (n,), votes (n,3) untuk hard.
    """
    P = np.stack([np.asarray(p, dtype=np.float64) for p in member_probs])      # (m, n, 3)
    m = P.shape[0]
    w = np.ones(m) if weights is None else np.asarray(weights, dtype=np.float64)
    w = w / w.sum()
    probs = np.tensordot(w, P, axes=1)                                          # (n, 3)
    if method in ("single", "soft"):
        pred = probs.argmax(1)
        return {"pred": pred, "probs": probs, "confidence": probs[np.arange(len(pred)), pred], "votes": None}
    if method != "hard":
        raise ValueError(f"method harus single/soft/hard, bukan {method!r}")
    member_pred = P.argmax(2)                                                   # (m, n)
    votes = np.stack([(member_pred == k).sum(0) for k in range(len(LABELS))], axis=1)  # (n, 3)
    order = list(range(m)) if tie_break_order is None else list(tie_break_order)
    pred = np.empty(member_pred.shape[1], dtype=int)
    for j in range(member_pred.shape[1]):
        tied = np.flatnonzero(votes[j] == votes[j].max())
        if len(tied) == 1:
            pred[j] = tied[0]
        else:                                    # pilih kelas dari anggota paling tepercaya yang memilih salah satu kelas seri
            pred[j] = next(member_pred[i, j] for i in order if member_pred[i, j] in tied)
    conf = votes[np.arange(len(pred)), pred] / m
    return {"pred": pred, "probs": probs, "confidence": conf, "votes": votes}


# =============================================================================
# 4. MEMUAT ARTEFAK DAN PREDIKSI
# =============================================================================
class _SklearnMember:
    """Pipeline scikit-learn tersimpan (TF-IDF + classifier). Input: daftar teks yang sudah di-classic()."""
    needs_torch = False

    def __init__(self, name, spec, root):
        import joblib
        self.name = name
        self.pipe = joblib.load(root / spec["file"])

    def predict_proba(self, clean_texts):
        return np.asarray(self.pipe.predict_proba(clean_texts), dtype=np.float32)


class _TorchMember:
    """Model BiLSTM / TextCNN: config JSON + vocabulary JSON + state_dict (.pt, aman dimuat dengan weights_only)."""
    needs_torch = True

    def __init__(self, name, spec, root):
        import torch
        n_threads = os.environ.get("SENTIMENT_TORCH_THREADS")
        if n_threads:
            torch.set_num_threads(int(n_threads))
        self.name = name
        cfg = json.loads((root / spec["config"]).read_text(encoding="utf-8"))
        self.max_len = int(cfg["max_len"])
        want, got = ARCH_VERSIONS.get(cfg["arch"], 1), int(cfg.get("arch_version", 1))
        if got != want:
            raise RuntimeError(f"Model {name}: bobot dilatih dengan versi arsitektur {got}, kode saat ini versi {want}. "
                               f"Jalankan ulang AS1 (setelah Runtime > Restart session) agar artefak dan kode cocok.")
        self.stoi = json.loads((root / spec["vocab"]).read_text(encoding="utf-8"))
        self.model = build_torch_model(cfg["arch"], cfg["params"])
        state = torch.load(root / spec["weights"], map_location="cpu", weights_only=True)
        self.model.load_state_dict(state)
        self.model.eval()

    def predict_proba(self, clean_texts):
        seqs = [encode_words(t, self.stoi, self.max_len) for t in clean_texts]
        return torch_predict_proba(self.model, seqs)


_MEMBER_TYPES = {"sklearn": _SklearnMember, "torch": _TorchMember}


class SentimentModel:
    """Memuat preprocessor + anggota ensemble terpilih dari folder artefak, lalu memprediksi teks mentah."""

    def __init__(self, artifact_dir: Optional[os.PathLike] = None, config: Optional[Dict[str, Any]] = None):
        """artifact_dir: folder artefak (default: ./artifacts atau env SENTIMENT_ARTIFACT_DIR).
        config: dict konfigurasi ensemble. Kosongkan untuk memakai artifacts/ensemble_config.json (hasil AS2).
                AS2 memakai argumen ini untuk menguji kombinasi lain dengan loader yang sama persis."""
        self.root = Path(artifact_dir or DEFAULT_ARTIFACT_DIR).resolve()
        if config is None:
            cfg_path = self.root / "ensemble_config.json"
            if not cfg_path.exists():
                raise FileNotFoundError(f"{cfg_path} tidak ditemukan. Jalankan AS1 lalu AS2 untuk membuat artefak.")
            config = json.loads(cfg_path.read_text(encoding="utf-8"))
        self.config = dict(config)
        self.registry = json.loads((self.root / "models" / "registry.json").read_text(encoding="utf-8"))
        self._check_versions()
        self.preprocessor = TextPreprocessor.load(self.root / "preprocessor.json")
        self.method = self.config["method"]
        self.member_names = list(self.config["members"])
        self.weights = self.config.get("weights")
        rank = self.config.get("tie_break_order") or self.member_names
        self.tie_break_order = [self.member_names.index(n) for n in rank if n in self.member_names]
        self.members = []
        for name in self.member_names:
            spec = self.registry[name]
            self.members.append(_MEMBER_TYPES[spec["type"]](name, spec, self.root))
        self.model_version = self.config.get("model_version", "unknown")
        self.needs_torch = any(m.needs_torch for m in self.members)

    # ------------------------------------------------------------------ util
    def _check_versions(self):
        vfile = self.root / "versions.json"
        if not vfile.exists():
            return
        trained = json.loads(vfile.read_text(encoding="utf-8"))
        try:
            import sklearn
            if trained.get("scikit-learn") and trained["scikit-learn"] != sklearn.__version__:
                warnings.warn(f"Artefak dilatih dengan scikit-learn {trained['scikit-learn']}, "
                              f"terpasang {sklearn.__version__}. Samakan versi (lihat requirements.txt).")
        except ImportError:
            pass

    @staticmethod
    def _validate(text) -> str:
        if not isinstance(text, str):
            raise InvalidTextError("Input harus berupa string.")
        if not text.strip():
            raise InvalidTextError("Teks ulasan kosong.")
        return text[:MAX_INPUT_CHARS]

    def member_probabilities(self, clean_texts: List[str]) -> Dict[str, np.ndarray]:
        return {m.name: m.predict_proba(clean_texts) for m in self.members}

    # ------------------------------------------------------------------ API
    def predict_batch(self, texts: Iterable[str], return_members: bool = False) -> List[Dict[str, Any]]:
        """Prediksi banyak teks sekaligus. Teks tidak valid tidak menggagalkan batch: hasilnya berisi kunci 'error'."""
        texts = list(texts)
        results: List[Optional[Dict[str, Any]]] = [None] * len(texts)
        ok_idx, ok_clean = [], []
        for i, t in enumerate(texts):
            try:
                t = self._validate(t)
                c = self.preprocessor.classic(t)
                if not c:
                    raise InvalidTextError("Teks tidak mengandung kata yang dapat dianalisis.")
                ok_idx.append(i); ok_clean.append(c)
            except InvalidTextError as e:
                results[i] = {"text": t if isinstance(t, str) else None, "error": str(e)}
        if ok_idx:
            mp = self.member_probabilities(ok_clean)
            comb = combine_member_probs([mp[n] for n in self.member_names], self.method,
                                        self.weights, self.tie_break_order)
            for r, i in enumerate(ok_idx):
                k = int(comb["pred"][r])
                res = {
                    "text": texts[i],
                    "clean_text": ok_clean[r],
                    "sentiment": LABELS[k],
                    "label_id": k,
                    "confidence": round(float(comb["confidence"][r]), 4),
                    "probabilities": {l: round(float(comb["probs"][r, j]), 4) for j, l in enumerate(LABELS)},
                    "method": self.method,
                    "model_version": self.model_version,
                }
                if comb["votes"] is not None:
                    res["votes"] = {l: int(comb["votes"][r, j]) for j, l in enumerate(LABELS)}
                if return_members:
                    res["members"] = {n: LABELS[int(mp[n][r].argmax())] for n in self.member_names}
                results[i] = res
        return results  # type: ignore[return-value]

    def predict(self, text: str, return_members: bool = False) -> Dict[str, Any]:
        """Prediksi satu teks. Melempar InvalidTextError bila input tidak valid."""
        res = self.predict_batch([text], return_members=return_members)[0]
        if "error" in res:
            raise InvalidTextError(res["error"])
        return res

    def info(self) -> Dict[str, Any]:
        return {"model_version": self.model_version, "method": self.method, "members": self.member_names,
                "weights": self.weights, "labels": LABELS, "artifact_dir": str(self.root),
                "metrics": self.config.get("metrics", {})}


# ------------------------------------------------------------------ singleton untuk backend
_MODEL: Optional[SentimentModel] = None
_LOCK = threading.Lock()


def get_model(artifact_dir: Optional[os.PathLike] = None) -> SentimentModel:
    """Muat model sekali saja (thread-safe), lalu pakai ulang."""
    global _MODEL
    if _MODEL is None:
        with _LOCK:
            if _MODEL is None:
                _MODEL = SentimentModel(artifact_dir)
    return _MODEL


def predict_sentiment(text: str, return_members: bool = False) -> Dict[str, Any]:
    """Interface utama untuk backend: satu ulasan -> dict hasil (lihat README untuk format)."""
    return get_model().predict(text, return_members=return_members)


def predict_batch(texts: Iterable[str], return_members: bool = False) -> List[Dict[str, Any]]:
    """Banyak ulasan sekaligus (lebih cepat dari memanggil predict_sentiment berulang)."""
    return get_model().predict_batch(texts, return_members=return_members)


if __name__ == "__main__":     # uji cepat: python sentiment_model.py "teks ulasan"
    import sys
    sample = sys.argv[1:] or ["Pizzanya enak banget, kejunya melimpah!", "Pengiriman lama dan pizzanya dingin.",
                              "Harga standar, rasanya biasa saja."]
    print(json.dumps(get_model().info(), indent=2, ensure_ascii=False))
    for r in predict_batch(sample):
        print(json.dumps(r, ensure_ascii=False))
