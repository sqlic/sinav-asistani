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
        with st.spinner("Materyaller sadece kendi içeriğiyle taranıyor ve sorular hazırlanıyor..."):
            try:
                genai.configure(api_key=api_key)
                
                # Kesin JSON çıktısı garantileyen yapılandırma
                generation_config = {
                    "response_mime_type": "application/json"
                }
                model = genai.GenerativeModel("gemini-3.6-flash", generation_config=generation_config)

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
                GÖREVİN: Yalnızca ve yalnızca sana ekte sunulan döküman/görsel içerisindeki bilgileri kullanarak {exam_type} formatında tam {num_questions} adet çoktan seçmeli soru hazırlamaktır.

                DÖKÜMAN METNİ:
                {extracted_pdf_text}

                KESİN VE KATI KURALLAR:
                1. KESİNLİKLE DIŞ BİLGİ KULLANMA: Sorulacak her bilgi verilen dökümanda birebir yer almalıdır.
                2. Yanıtını aşağıda belirtilen JSON anahtar isimleriyle (soru, secenekler, dogru_index, aciklama) bir liste olarak döndür.
                
                JSON ŞEMASI ÖRNEĞİ:
                [
                    {{
                        "soru": "Metindeki bilgiye dayalı soru kökü...",
                        "secenekler": ["A) Şık", "B) Şık", "C) Şık", "D) Şık", "E) Şık"],
                        "dogru_index": 0,
                        "aciklama": "Doğru cevabın dökümandaki yeri ve gerekçesi..."
                    }}
                ]
                """

                content_payload.insert(0, prompt)
                response = model.generate_content(content_payload)
                raw_text = response.text.strip()

                parsed_data = json.loads(raw_text)

                # Eğer model veriyi {"questions": [...]} veya bir obje içine sardıysa listeyi çıkar
                if isinstance(parsed_data, dict):
                    for val in parsed_data.values():
                        if isinstance(val, list):
                            parsed_data = val
                            break

                # Anahtar isimlerini standartlaştır (Türkçe/İngilizce uyumluluğu)
                normalized_questions = []
                for item in parsed_data:
                    q_text = item.get("soru") or item.get("question") or item.get("soru_metni", "")
                    q_opts = item.get("secenekler") or item.get("options") or item.get("choices", [])
                    q_ans = item.get("dogru_index") if "dogru_index" in item else item.get("correct_answer_index", item.get("answer_index", 0))
                    q_desc = item.get("aciklama") or item.get("explanation") or ""
                    
                    if q_text and q_opts:
                        normalized_questions.append({
                            "soru": q_text,
                            "secenekler": q_opts,
                            "dogru_index": int(q_ans),
                            "aciklama": q_desc
                        })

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
