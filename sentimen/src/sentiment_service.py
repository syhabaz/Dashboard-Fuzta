
from model import get_model


class SentimentService:
    """
    Service untuk menjalankan prediksi sentiment
    menggunakan model ensemble yang sudah dilatih.
    """

    def __init__(self):
        self.model = get_model()

    def predict_batch(self, comments):
        """
        Melakukan prediksi sentiment terhadap
        sekumpulan komentar.

        Parameters
        ----------
        comments : list[str]
            Daftar teks komentar pelanggan.

        Returns
        -------
        list[dict]
            Hasil prediksi sentiment.
        """

        if not comments:
            return []

        if not all(isinstance(comment, str) for comment in comments):
            raise TypeError("Semua komentar harus berupa string.")

        results = self.model.predict_batch(comments)

        return results
