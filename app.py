import streamlit as st
import google.generativeai as genai
from PIL import Image
from pypdf import PdfReader
import json

st.set_page_config(page_title="Sınav Hazırlama Asistanı", page_icon="📝", layout="wide")

st.title("📝 Notlardan & PDF'ten ÖSYM Tarzı Sınav Oluşturucu")
st.write("Ders notlarının fotoğraflarını veya PDF dökümanlarını yükle, interaktif sınavını çöz!")

# API Anahtarını Secrets'tan otomatik al
api_key = st.secrets.get("GEMINI_API_KEY")

# Yan Panel: Ayarlar
with st.sidebar:
    st.header("⚙️ Ayarlar")
    if not api_key:
        api_key = st.text_input("Google AI Studio API Key:", type="password")
        st.markdown("[API Anahtarını Buradan Al](https://aistudio.google.com/)")
    else:
        st.success("✓ API Anahtarı Tanımlı")
        
    num_questions = st.slider("Hazırlanacak Soru Sayısı:", min_value=5, max_value=100, value=20, step=5)
    exam_type = st.selectbox("Sınav Formatı:", ["KPSS (Genel Yetenek - Genel Kültür)", "KPSS Eğitim Bilimleri", "YKS (TYT/AYT)", "ÖABT"])

# Görsel ve PDF Yükleme Alanı
uploaded_files = st.file_uploader(
    "Ders notları (Görsel veya PDF) seçin:", 
    type=["jpg", "jpeg", "png", "pdf"], 
    accept_multiple_files=True
)

if "questions" not in st.session_state:
    st.session_state.questions = []
if "user_answers" not in st.session_state:
    st.session_state.user_answers = {}

if uploaded_files and api_key:
    if st.button("🚀 Sınavı Oluştur", type="primary"):
        with st.spinner("Materyaller (Görseller / PDF) taranıyor ve ÖSYM formatında sorular hazırlanıyor..."):
            try:
                genai.configure(api_key=api_key)
                model = genai.GenerativeModel("gemini-3.6-flash")

                content_payload = []
                extracted_pdf_text = ""

                for file in uploaded_files:
                    if file.name.lower().endswith(".pdf"):
                        reader = PdfReader(file)
                        for page in reader.pages:
                            text = page.extract_text()
                            if text:
                                extracted_pdf_text += text + "\n"
                    else:
                        content_payload.append(Image.open(file))

                prompt = f"""
                Sen uzman bir ÖSYM soru hazırlama komisyonu üyesisin.
                Ekteki tüm döküman ve notlardaki bilgileri eksiksiz analiz ederek {exam_type} tarzında tam olarak {num_questions} adet çoktan seçmeli soru hazırla.
                
                Döküman Metin İçeriği (Varsa):
                {extracted_pdf_text}

                Kurallar:
                1. Sorular öncüllü (I-II-III), bilgi taramalı, eşleştirmeli ve ÖSYM çeldirici mantığına uygun olmalı.
                2. Çıktıyı SADECE geçerli bir JSON formatında ver. Kod bloğu işareti (```json vs.) kullanma, doğrudan JSON listesi döndür.
                
                JSON Formatı:
                [
                    {{
                        "soru": "Soru metni...",
                        "secenekler": ["A) Şık 1", "B) Şık 2", "C) Şık 3", "D) Şık 4", "E) Şık 5"],
                        "dogru_index": 0,
                        "aciklama": "Notlardaki bilgiye göre doğru cevabın detaylı gerekçesi..."
                    }}
                ]
                """

                content_payload.insert(0, prompt)
                response = model.generate_content(content_payload)
                raw_text = response.text.strip()
                
                if raw_text.startswith("```json"):
                    raw_text = raw_text[7:]
                if raw_text.startswith("```"):
                    raw_text = raw_text[3:]
                if raw_text.endswith("```"):
                    raw_text = raw_text[:-3]

                st.session_state.questions = json.loads(raw_text.strip())
                st.session_state.user_answers = {}
                st.success(f"{len(st.session_state.questions)} soru başarıyla hazırlandı!")
            except Exception as e:
                st.error(f"Bir hata oluştu: {str(e)}")

# İnteraktif Soru Çözüm Ekranı
if st.session_state.questions:
    st.divider()
    dogru_sayisi = 0
    yanlis_sayisi = 0

    for idx, q in enumerate(st.session_state.questions):
        st.markdown(f"### Soru {idx + 1}")
        st.write(q["soru"])
        
        user_choice = st.radio(
            f"Seçiminiz (Soru {idx+1}):",
            options=range(len(q["secenekler"])),
            format_func=lambda x: q["secenekler"][x],
            key=f"q_{idx}",
            index=None
        )

        if user_choice is not None:
            st.session_state.user_answers[idx] = user_choice
            if user_choice == q["dogru_index"]:
                st.success(f"✓ Doğru! {q['aciklama']}")
                dogru_sayisi += 1
            else:
                st.error(f"✗ Yanlış! Doğru Cevap: {q['secenekler'][q['dogru_index']]}")
                st.info(f"💡 Açıklama: {q['aciklama']}")

    # Canlı İstatistik
    cevaplanan = len(st.session_state.user_answers)
    if cevaplanan > 0:
        st.sidebar.divider()
        st.sidebar.markdown(f"### 📊 Canlı İstatistik")
        st.sidebar.write(f"**Cevaplanan:** {cevaplanan} / {len(st.session_state.questions)}")
        st.sidebar.write(f"✅ **Doğru:** {dogru_sayisi}")
        st.sidebar.write(f"❌ **Yanlış:** {cevaplanan - dogru_sayisi}")
