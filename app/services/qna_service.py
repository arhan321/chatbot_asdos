import os
import logging

import pandas as pd
from flask import current_app
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class QnAService:
    def __init__(self):
        # ambil threshold dari config (default 0.25)
        self.confidence_threshold = current_app.config.get(
            "CONFIDENCE_THRESHOLD", 0.25
        )

        # supaya dataset & model cuma diload sekali per aplikasi
        if not hasattr(current_app, "qna_model"):
            current_app.qna_model = self._load_qna_data()

        self.vectorizer = current_app.qna_model["vectorizer"]
        self.tfidf_matrix = current_app.qna_model["tfidf_matrix"]
        self.questions = current_app.qna_model["questions"]
        self.answers = current_app.qna_model["answers"]

    # ---------- LOAD DATASET DARI EXCEL ----------
    def _load_qna_data(self):
        """
        Baca semua file .xlsx di folder datasets/.
        Mencoba dua lokasi:
        1) <root_app>/datasets
        2) <project_root>/datasets  (satu level di atas folder app)
        """
        base_path = current_app.root_path              # misal: .../chatbot_asdos/app
        project_root = os.path.abspath(os.path.join(base_path, os.pardir))

        possible_dirs = [
            os.path.join(base_path, "datasets"),       # .../app/datasets
            os.path.join(project_root, "datasets"),    # .../datasets
        ]

        datasets_dir = None
        for d in possible_dirs:
            if os.path.isdir(d):
                datasets_dir = d
                break

        if datasets_dir is None:
            logging.warning(
                f"Folder datasets tidak ditemukan. Dicoba di: {possible_dirs}"
            )
            return self._empty_model()

        logging.info(f"Menggunakan folder datasets: {datasets_dir}")

        all_questions = []
        all_answers = []

        for filename in os.listdir(datasets_dir):
            if not filename.lower().endswith(".xlsx"):
                continue

            path = os.path.join(datasets_dir, filename)
            try:
                df = pd.read_excel(path)
                # rapikan nama kolom
                df.columns = [c.strip() for c in df.columns]

                if "Question" not in df.columns or "Answer" not in df.columns:
                    logging.warning(
                        f"File {filename} tidak punya kolom 'Question' / 'Answer'"
                    )
                    continue

                df = df[["Question", "Answer"]].dropna()

                all_questions.extend(df["Question"].astype(str).tolist())
                all_answers.extend(df["Answer"].astype(str).tolist())

                logging.info(f"Berhasil load {len(df)} data dari {filename}")

            except Exception as e:
                logging.error(f"Gagal baca {path}: {e}")

        if not all_questions:
            logging.error(
                "Tidak ada data Q&A yang berhasil dimuat dari folder datasets."
            )
            return self._empty_model()

        # buat vektorisasi TF-IDF dari semua pertanyaan
        vectorizer = TfidfVectorizer()
        tfidf_matrix = vectorizer.fit_transform(all_questions)

        return {
            "vectorizer": vectorizer,
            "tfidf_matrix": tfidf_matrix,
            "questions": all_questions,
            "answers": all_answers,
        }

    def _empty_model(self):
        """
        Fallback kalau dataset gagal terbaca sama sekali.
        """
        vectorizer = TfidfVectorizer()
        tfidf_matrix = vectorizer.fit_transform(["dummy question"])
        return {
            "vectorizer": vectorizer,
            "tfidf_matrix": tfidf_matrix,
            "questions": ["dummy question"],
            "answers": ["Maaf, belum ada data jawaban di sistem."],
        }

    # ---------- LOGIKA PENCARIAN JAWABAN ----------
    def get_answer(self, question_text: str):
        question_text = (question_text or "").strip()
        if not question_text:
            return "Pertanyaannya masih kosong, coba tulis lagi ya 😊", 0.0

        try:
            # ubah pertanyaan user ke vektor
            query_vec = self.vectorizer.transform([question_text])
            similarities = cosine_similarity(query_vec, self.tfidf_matrix)[0]

            best_index = similarities.argmax()
            best_score = float(similarities[best_index])
            best_answer = self.answers[best_index]

            # debug: kalau mau lihat di terminal
            current_app.logger.info(
                f"Pencarian QnA: skor={best_score:.3f} pertanyaan_terdekat='{self.questions[best_index]}'"
            )

            if best_score >= self.confidence_threshold:
                return best_answer, best_score
            else:
                return (
                    "Hmm, sepertinya aku belum punya jawaban yang pas. "
                    "Coba ubah kata-katanya atau tanya topik lain seputar IPA/IPS ya! 😊",
                    best_score,
                )

        except Exception as e:
            current_app.logger.error(f"Error di lokal QnAService: {e}")
            return (
                "Aduh, ada sedikit gangguan saat mencari jawaban di database. "
                "Coba tanya lagi nanti ya! 🙏",
                0.0,
            )
