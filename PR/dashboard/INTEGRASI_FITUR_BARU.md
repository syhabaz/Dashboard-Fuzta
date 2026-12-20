# Integrasi tab Chatbot, Forecasting, dan Sentiment Analysis

## Chatbot
Atur `CHATBOT_API_URL` dan `CHATBOT_API_KEY` pada Streamlit Cloud → App settings → Secrets. URL harus mengarah ke server FastAPI yang sudah online (bukan localhost).

## Forecasting
Folder `forecasting_engine/models` berisi model BiLSTM, scaler, dan Random Forest. Tab mengambil data historis dari tabel `mart.vw_chatbot_transactions` dengan kolom `order_time`, `outlet`, dan `total_sales`.

## Sentiment Analysis
Tab membaca hasil yang telah diproses worker dari `mart.customer_comments` dan `mart.comment_sentiment`. Kolom yang digunakan: `comment_id`, `comment_text`, `comment_date`, `outlet_name`, `sentiment_label`, dan `confidence`.

## Catatan deployment
Model TensorFlow menambah ukuran dependency dan waktu build Streamlit Cloud. Uji terlebih dahulu pada environment Python yang sama dengan deployment. Jangan commit `.env` atau API key.
