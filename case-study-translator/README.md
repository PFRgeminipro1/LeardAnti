# Case Study: Hybrid Free Novel & Comic Translator (ZH / EN / JA / KO → Thai + TTS)

เว็บแอปพลิเคชันต้นแบบประกอบบทเรียน [บทที่ 8](../docs/08-case-study-ai-translator.md) ของคู่มือ Google Antigravity

## ฟีเจอร์หลัก
* **แปลนิยาย 4 ภาษาเป็นไทย (จีน, อังกฤษ, ญี่ปุ่น, เกาหลี → ไทย):** รองรับไฟล์ `.txt`, `.md`, `.epub` (ไม่มี DRM) และแหล่งข้อมูลสาธารณะใน Allowlist ที่อนุญาตตาม `robots.txt`
* **แปลภาพคอมิก (Manga / Manhwa / Manhua):** ตรวจจับข้อความ (Local EasyOCR 0 โทเคน หรือ Vision Fallback), ลบข้อความเดิมในบอลลูน และจัดวางภาษาไทยโดยสระ/วรรณยุกต์ไม่แตกบรรทัด พร้อมแก้ไขข้อความและดาวน์โหลดภาพได้
* **ประหยัดโทเคนสูงสุด (Hybrid Free):** ใช้ SQLite SHA-256 Cache + Numbered Batch Packing + Dynamic Glossary + Pre-clean Bypass สลับได้ระหว่าง **Gemini Free Tier**, **Local Ollama (0 โทเคน)** และ **Offline Demo Mode**
* **อ่านออกเสียงภาษาไทย (Thai TTS):** ใช้ Neural TTS ฟรี (`edge-tts` เสียง Premwadee / Niwat พร้อมแคชไฟล์ `.mp3`) และสลับไปใช้ Web Speech API ของเบราว์เซอร์อัตโนมัติเมื่อออฟไลน์
* **Rate-Limit Guard:** ควบคุม RPM/TPM แบบ Sliding Window พร้อม Exponential Backoff และ Circuit Breaker

## วิธีรันอย่างรวดเร็ว (Windows PowerShell)

```powershell
cd e:\LeardAnti\case-study-translator
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt

# (ทางเลือก) ตั้งค่า GEMINI_API_KEY หรือ Ollama ใน .env
Copy-Item .env.example .env

# รันเว็บแอป
.\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000
```

เปิดใช้งานได้ที่ `http://127.0.0.1:8000`
