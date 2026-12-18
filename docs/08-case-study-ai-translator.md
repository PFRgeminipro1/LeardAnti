# บทที่ 8: Case Study — สร้างเว็บแอปแปลนิยายและคอมิก 4 ภาษาแบบประหยัดโทเคน + อ่านออกเสียงไทย (TTS)

บทเรียนนี้แสดงการนำ **Google Antigravity** (ตั้งแต่ `/plan` ไปจนถึงการเขียนโค้ดและรัน Automated Tests) มาพัฒนาเว็บแอปพลิเคชันจริงในโฟลเดอร์ [`../case-study-translator/`](../case-study-translator/) สำหรับแปลนิยายและภาพคอมิก (มังงะ / มังฮวา / ม่านฮวา / คอมิกอังกฤษ) จาก **จีน อังกฤษ ญี่ปุ่น เกาหลี เป็นภาษาไทย**

---

## 8.1 โจทย์ทางวิศวกรรม (Engineering Requirements)

1. **แปลนิยายหลายภาษาเป็นไทย (ZH / EN / JA / KO → TH):** รักษาความสม่ำเสมอของชื่อตัวละคร ชื่อวิชา และสรรพนามภาษาไทยตลอดทั้งเรื่อง
2. **แปลภาพคอมิก:** ตรวจจับกรอบข้อความ (OCR) → ลบข้อความเดิมในบอลลูน → จัดวางคำแปลภาษาไทยลงในภาพโดยสระและวรรณยุกต์ไม่ลอย
3. **ประหยัดโทเคนสูงสุดและใช้งานฟรี (Hybrid Free Architecture):** ใช้งานได้ฟรีทั้งโหมด Local 100% (Ollama + EasyOCR) และโหมด Cloud Free Tier (Gemini API)
4. **อ่านออกเสียงภาษาไทย (Thai TTS):** ฟังนิยายต่อเนื่องทีละย่อหน้า หรือคลิกฟังเสียงบทพูดในบอลลูนคอมิก
5. **ไม่ถูกระงับบัญชี API และเคารพกติกาเว็บต้นทาง:** มีระบบควบคุมโควตา RPM/TPM + Circuit Breaker และจำกัดการดึงเว็บเฉพาะแหล่งข้อมูลเปิดที่อนุญาตตาม `robots.txt`

---

## 8.2 สถาปัตยกรรมระบบ (System Architecture)

```mermaid
flowchart TD
    User["ผู้ใช้ (Browser UI)"]
    FastAPI["FastAPI Backend (app/main.py)"]
    Ingest["Compliant Ingestion (.txt / .epub / .zip / Allowlisted Open URL + robots.txt)"]
    SQLite["SQLite WAL Cache (SHA-256 Translation, HTTP & Metrics)"]
    OCR["Comic OCR Stage (Local EasyOCR 0-Token / Vision Fallback)"]
    Optimizer["5-Layer Token Optimizer (Pre-clean, Cache, Batching, Dynamic Glossary, Rolling Context)"]
    Guard["AsyncQuotaGuard (RPM/TPM Sliding Window + Backoff + Circuit Breaker)"]
    Providers["AI Providers (Gemini Free Tier / Local Ollama / Offline Demo)"]
    Renderer["Pillow Bubble Masking & Thai Word-Wrap Renderer"]
    TTS["Thai TTS (edge-tts Neural MP3 Cache + Web Speech API Fallback)"]

    User --> FastAPI
    FastAPI --> Ingest
    Ingest --> SQLite
    FastAPI --> OCR
    OCR --> Optimizer
    Ingest --> Optimizer
    Optimizer --> SQLite
    Optimizer --> Guard
    Guard --> Providers
    Providers --> SQLite
    SQLite --> Renderer
    SQLite --> TTS
    Renderer --> User
    TTS --> User
```

---

## 8.3 เจาะลึก 5 เทคนิคลดการใช้โทเคนลง 70–90%

ในไฟล์ [`app/services/translator.py`](../case-study-translator/app/services/translator.py) ระบบใช้ 5 กลยุทธ์ทำงานร่วมกัน:

1. **Pre-cleaning & Divider Bypass:**
   บรรทัดคั่นฉาก เช่น `***`, `===`, `---` หรือตัวเลขล้วน จะถูกคัดแยกออกตั้งแต่ต้น ไม่ถูกส่งไปหา LLM เลย (ใช้ 0 โทเคน)
2. **Per-Segment SHA-256 Content Cache (`cache_db.py`):**
   ทุกย่อหน้าและทุกบอลลูนคำพูดจะถูกคำนวณแฮช `SHA-256(src_lang + dst_lang + glossary_sig + normalized_text)` หากประโยคนั้นเคยแปลแล้ว (เช่น ชื่อท่าไม้ตาย คำอุทาน หรือการเปิดอ่านซ้ำ) ระบบดึงคำแปลจาก SQLite ทันทีในระดับมิลลิวินาทีโดยเสีย **0 โทเคน**
3. **Numbered Batch Packing (`[[1]]..[[20]]`):**
   แทนที่จะยิง API ทีละย่อหน้า (ซึ่งต้องเสียค่า System Prompt ซ้ำ ๆ รอบละ ~95 โทเคน และเปลืองโควตา RPM) ระบบจะมัดรวมสูงสุด 20 ย่อหน้าส่งในคำขอเดียว ช่วยลดค่า Overhead ของ System Prompt ลงกว่า **85%** และลดจำนวน Request ต่อนาทีลง 20 เท่า
4. **Dynamic Glossary Filtering:**
   หากโปรเจกต์มีคลังศัพท์ตัวละคร/สถานที่ 500 คำ ระบบจะไม่แนบทั้ง 500 คำไปกับทุก Prompt แต่จะสแกนข้อความใน Batch นั้นแล้วคัดเฉพาะคำที่ **ปรากฏจริงในรอบนั้น** แนบเข้าไปเท่านั้น
5. **Rolling Mini-Context:**
   ส่งเฉพาะประโยคภาษาไทยล่าสุด ~120 ตัวอักษรเป็นบริบทอ้างอิงโทนภาษาและสรรพนาม (เช่น *ข้า/เจ้า* หรือ *ผม/คุณ*) แทนการส่งประวัติทั้งบทซ้ำ

---

## 8.4 ไปป์ไลน์แปลภาพคอมิกและการตัดคำภาษาไทย

ในไฟล์ [`app/services/comic_pipeline.py`](../case-study-translator/app/services/comic_pipeline.py) แบ่งการทำงานเป็น 3 ขั้นตอน:

1. **OCR & Bubble Grouping:** ใช้ `EasyOCR` บนเครื่อง (0 โทเคน รองรับ `ja`, `ko`, `ch_sim`, `en`) แล้วรวมบรรทัดที่อยู่ใกล้กันในระยะ `26px` เข้าเป็นกรอบ Speech Bubble เดียวกัน เพื่อให้แปลเป็นประโยคสมบูรณ์
2. **Batch Dialogue Translation:** ส่งข้อความทุกบอลลูนในหน้าเดียวกันเข้า LLM พร้อมกันใน Batch เดียว ทำให้บทสนทนาถาม-ตอบระหว่างตัวละครสอดคล้องกัน
3. **Adaptive Bubble Masking & Thai Cluster Wrapping:**
   * สุ่มสีพื้นหลังบริเวณขอบด้านในของบอลลูนเพื่อระบายทับอักษรต้นฉบับอย่างกลมกลืน และคำนวณค่าความสว่าง (Luminance) เพื่อเลือกสีตัวอักษรขาวหรือดำอัตโนมัติ
   * จัดกลุ่มพยัญชนะไทยเข้ากับสระบน/ล่างและวรรณยุกต์ (`ั ิ ี ึ ื ุ ู ่ ้ ๊ ๋ ็`) ก่อนตัดบรรทัด ป้องกันปัญหาสระลอยหรือวรรณยุกต์ตกไปอยู่ต้นบรรทัดใหม่

---

## 8.5 การป้องกันการติด Rate Limit และการดึงข้อมูลอย่างถูกกติกา

### 1. ป้องกัน API Key ถูกระงับ (`app/core/rate_limiter.py`)
* **Dual Sliding-Window Limiter:** ควบคุมทั้งจำนวนคำขอต่อนาที (`MAX_RPM=10`) และจำนวนโทเคนต่อนาที (`MAX_TPM=120000`) ให้ต่ำกว่าเพดานของ Free Tier เสมอ
* **Exponential Backoff + Jitter & `Retry-After`:** หากผู้ให้บริการตอบกลับ HTTP `429` หรือ `503` ระบบจะอ่าน Header `Retry-After` และถอยรอแบบทวีคูณแทนการยิงซ้ำทันที
* **Circuit Breaker & Auto-Failover:** หากเกิด `429` ต่อเนื่องครบจำนวนครั้งที่กำหนด ระบบจะตัดวงจรชั่วคราวและสลับไปใช้ **Local Ollama** หรือโหมดสำรองอัตโนมัติ

### 2. การนำเข้าเนื้อหาอย่างถูกลิขสิทธิ์ (`app/services/ingestion.py`)
* รองรับไฟล์ที่ผู้ใช้นำเข้าเองโดยตรง ได้แก่ `.txt`, `.md`, `.epub` (เฉพาะไฟล์ที่ไม่มี DRM) และรูปภาพ `.png`, `.jpg`, `.webp`, `.zip` (พร้อมระบบป้องกัน Zip Slip และจำกัดขนาดแตกไฟล์)
* สำหรับการดึงผ่าน URL ระบบจำกัดเฉพาะโดเมนข้อมูลเปิดใน `OPEN_CONTENT_ALLOWLIST` (เช่น Project Gutenberg, Wikisource) โดยตรวจสอบ `/robots.txt` ก่อนทุกครั้ง มี Cooldown เว้นระยะต่อโดเมน และแคชผลลัพธ์ลง SQLite เพื่อไม่สร้างภาระให้เซิร์ฟเวอร์ต้นทาง

---

## 8.6 วิธีติดตั้งและรันเว็บแอป Case Study

เปิด Terminal ที่โฟลเดอร์ `e:\LeardAnti\case-study-translator` แล้วรันคำสั่งต่อไปนี้:

```powershell
# 1. สร้าง Virtual Environment และติดตั้งไลบรารีหลัก
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt

# 2. (ทางเลือก) ติดตั้ง Local Neural OCR สำหรับอ่านภาพมังงะ/มังฮวาจริงแบบ 0 โทเคน
.\.venv\Scripts\pip install easyocr

# 3. (ทางเลือก) คัดลอกไฟล์ .env เพื่อใส่ GEMINI_API_KEY หรือตั้งค่า Ollama
Copy-Item .env.example .env

# 4. รันชุดทดสอบอัตโนมัติ
.\.venv\Scripts\python -m unittest discover -s tests -v

# 5. เปิดเซิร์ฟเวอร์เว็บแอปที่พอร์ต 8000
.\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000
```

จากนั้นเปิดเบราว์เซอร์ไปที่ `http://127.0.0.1:8000` เพื่อทดลองใช้งานทั้งโหมดแปลนิยาย 4 ภาษา โหมดแปลภาพคอมิก และระบบเสียงอ่านภาษาไทยได้ทันที

---

[← บทที่ 7: ตารางสรุปคีย์ลัดและคำสั่งสำคัญ](07-cheat-sheet.md) | [กลับหน้าสารบัญ](../README.md)
