import streamlit as st
import google.generativeai as genai
from PIL import Image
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

def extract_questions_from_any(data):
    """Her türlü karmaşık JSON yapısından soru listesini bulup çıkarır."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for val in data.values():
            if isinstance(val, list) and len(val) > 0 and isinstance(val[0], dict):
                return val
        for val in data.values():
            res = extract_questions_from_any(val)
            if res:
                return res
    return []

if uploaded_files and api_key:
    if st.button("🚀 Sınavı Oluştur", type="primary"):
        with st.spinner("Dökümanlar doğrudan yapay zekâ vizyonuyla taranıyor..."):
            try:
                genai.configure(api_key=api_key)
                
                generation_config = {
                    "response_mime_type": "application/json"
                }
                model = genai.GenerativeModel("gemini-3.6-flash", generation_config=generation_config)

                content_payload = []

                for file in uploaded_files:
                    file_bytes = file.read()
                    if file.name.lower().endswith(".pdf"):
                        content_payload.append({
                            "mime_type": "application/pdf",
                            "data": file_bytes
                        })
                    else:
                        content_payload.append(Image.open(file))

                prompt = f"""
                Sen uzman bir ÖSYM soru hazırlama komisyonu üyesisin.
                GÖREVİN: Ekte sana gönderilen görsel ve PDF içeriklerindeki bilgileri kullanarak {exam_type} formatında tam {num_questions} adet çoktan seçmeli soru hazırlamaktır.

                KURALLAR:
                1. Sorulacak her bilgi ekteki dökümanda birebir yer almalıdır. Dışarıdan bilgi ekleme.
                2. Yanıtını aşağıdaki JSON şemasına tam uyumlu bir liste olarak ver.

                İSTENEN JSON FORMATI:
                [
                    {{
                        "soru": "Metne dayalı soru kökü...",
                        "secenekler": ["A) Şık 1", "B) Şık 2", "C) Şık 3", "D) Şık 4", "E) Şık 5"],
                        "dogru_index": 0,
                        "aciklama": "Notlardaki şu bilgiye göre: ..."
                    }}
                ]
                """

                content_payload.insert(0, prompt)
                response = model.generate_content(content_payload)
                raw_text = response.text.strip()

                parsed_json = json.loads(raw_text)
                raw_list = extract_questions_from_any(parsed_json)

                normalized_questions = []
                for item in raw_list:
                    if not isinstance(item, dict):
                        continue
                    
                    q_text = item.get("soru") or item.get("question") or item.get("soru_metni", "")
                    q_opts = item.get("secenekler") or item.get("options") or item.get("choices", [])
                    q_ans = item.get("dogru_index") if "dogru_index" in item else item.get("correct_answer_index", item.get("answer_index", 0))
                    q_desc = item.get("aciklama") or item.get("explanation") or ""
                    
                    if q_text and q_opts and isinstance(q_opts, list):
                        normalized_questions.append({
                            "soru": q_text,
                            "secenekler": q_opts,
                            "dogru_index": int(q_ans) if str(q_ans).isdigit() else 0,
                            "aciklama": q_desc
                        })

                if not normalized_questions:
                    st.warning("Döküman analiz edildi fakat soru listesi ayrıştırılamadı. Lütfen tekrar deneyin.")
                else:
                    st.session_state.questions = normalized_questions
                    st.session_state.user_answers = {}
                    st.success(f"{len(normalized_questions)} soru başarıyla hazırlandı!")
            except Exception as e:
                st.error(f"Bir hata oluştu: {str(e)}")

# İnteraktif Soru Çözüm Ekranı
if st.session_state.questions:
    st.divider()
    dogru_sayisi = 0
    yanlis_sayisi = 0

    for idx, q in enumerate(st.session_state.questions):
        st.markdown(f"### Soru {idx + 1}")
        st.write(q.get("soru", ""))
        
        secenekler = q.get("secenekler", [])
        dogru_idx = q.get("dogru_index", 0)
        aciklama = q.get("aciklama", "")

        user_choice = st.radio(
            f"Seçiminiz (Soru {idx+1}):",
            options=range(len(secenekler)),
            format_func=lambda x, opts=secenekler: opts[x],
            key=f"q_{idx}",
            index=None
        )

        if user_choice is not None:
            st.session_state.user_answers[idx] = user_choice
            if user_choice == dogru_idx:
                st.success(f"✓ Doğru! {aciklama}")
                dogru_sayisi += 1
            else:
                st.error(f"✗ Yanlış! Doğru Cevap: {secenekler[dogru_idx] if dogru_idx < len(secenekler) else ''}")
                st.info(f"💡 Açıklama: {aciklama}")

    # Canlı İstatistik
    cevaplanan = len(st.session_state.user_answers)
    if cevaplanan > 0:
        st.sidebar.divider()
        st.sidebar.markdown("### 📊 Canlı İstatistik")
        st.sidebar.write(f"**Cevaplanan:** {cevaplanan} / {len(st.session_state.questions)}")
        st.sidebar.write(f"✅ **Doğru:** {dogru_sayisi}")
        st.sidebar.write(f"❌ **Yanlış:** {cevaplanan - dogru_sayisi}")
