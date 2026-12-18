# คู่มือการพัฒนาซอฟต์แวร์เต็มรูปแบบด้วย Google Antigravity (ฉบับสมบูรณ์)

ยินดีต้อนรับสู่คู่มือฉบับสมบูรณ์สำหรับการพัฒนาซอฟต์แวร์ด้วย **Google Antigravity** ครอบคลุมตั้งแต่การเริ่มต้นตั้งค่า การใช้งาน **Antigravity IDE**, **Antigravity App**, **Antigravity CLI (`agy`)**, **Python SDK** ไปจนถึงการปรับแต่งระบบ **Rules, Skills, Plugins, Hooks, MCP** และการทำงานร่วมกับ **Multi-Agent**

---

## สารบัญคู่มือ (แยกตามบท)

| บทที่ | หัวข้อ | รายละเอียดโดยย่อ |
| :--- | :--- | :--- |
| **บทที่ 1** | [ภาพรวมระบบ บัญชี โมเดล AI และความปลอดภัย](docs/01-overview-and-setup.md) | เลือกเครื่องมือให้เหมาะกับงาน, ประเภทบัญชีและแพ็กเกจ, การเลือกโมเดล (Neon/Carbon/Hydrogen/Orchestrator), การตั้งค่า Sandbox และ Permissions |
| **บทที่ 2** | [คู่มือ Antigravity IDE และ Extensions](docs/02-antigravity-ide.md) | การใช้งาน Tab (Autocomplete/Supercomplete/Jump/Import), Inline Command (`Ctrl+I`), Sidebar Agent, Code Lenses, Visual Diff และ Diagnostic Auto-Fix |
| **บทที่ 3** | [คู่มือ Antigravity App และ CLI (`agy`)](docs/03-antigravity-app-and-cli.md) | การใช้งาน Desktop Command Center, Sidebar, Chat Canvas (`/` และ `@`), Auxiliary Pane และการสั่งงานผ่าน Terminal CLI |
| **บทที่ 4** | [เวิร์กโฟลว์พัฒนาซอฟต์แวร์เต็มรูปแบบ (End-to-End SDLC)](docs/04-full-sdlc-workflow.md) | ขั้นตอนการทำงานจริงตั้งแต่ `/grill-me`, `/plan`, ลงมือเขียนโค้ด, รัน Test, ทดสอบเว็บจริงด้วย `/browser` จนถึงการ Review |
| **บทที่ 5** | [การปรับแต่งโปรเจกต์ (Rules, Skills, Plugins, Hooks, MCP)](docs/05-customization-and-mcp.md) | โครงสร้างโฟลเดอร์ `.agents/`, ลำดับความสำคัญของการโหลด (Priority), การสร้าง Rules/Skills และเชื่อมต่อเครื่องมือภายนอกผ่าน MCP |
| **บทที่ 6** | [เทคนิคขั้นสูง: Subagents, Automation และ Python SDK](docs/06-advanced-agents-and-sdk.md) | การทำงานขนานด้วย Subagents & `/teamwork`, `/boost`, `/goal`, ตั้งเวลาด้วย `/schedule` และเขียนโค้ดควบคุม Agent ผ่าน Python SDK |
| **บทที่ 7** | [ตารางสรุปคีย์ลัดและคำสั่งสำคัญ (Cheat Sheet)](docs/07-cheat-sheet.md) | รวมคีย์ลัด IDE, Slash Commands ยอดนิยม, คำสั่ง CLI และลิงก์เอกสารทางการ |
| **บทที่ 8** | [Case Study: เว็บแอปแปลนิยาย & คอมิก 4 ภาษา + TTS](docs/08-case-study-ai-translator.md) | กรณีศึกษาพร้อมโค้ดรันได้จริง (`case-study-translator/`): แปล ZH/EN/JA/KO → ไทย, OCR วางคำแปลบนภาพ, ประหยัดโทเคน 70–90% และ Rate-Limit Guard |

---

## เริ่มต้นอย่างรวดเร็ว (Quick Start)

1. **เลือกเครื่องมือให้ตรงกับบัญชีของคุณ:**
   * ใช้ **Personal Google Account** → ใช้ได้ทั้ง **Antigravity IDE**, **Antigravity App**, **IDE Extensions** และ **CLI (`agy`)**
   * ใช้ **Google Workspace / Team / PAYG / Enterprise** → ใช้ **Antigravity App**, **IDE Extensions** หรือ **CLI (`agy`)**
2. **ตั้งค่าความปลอดภัยระดับโปรเจกต์:** เปิด **Settings** แล้วเลือก **Tool Execution Policy** (เช่น `request-review` หรือ `proceed-in-sandbox`) และเปิด **Terminal Sandbox** ตามความเหมาะสม
3. **เริ่มโปรเจกต์แรกด้วย 3 ขั้นตอน:**
   * ใช้ `/grill-me` เพื่อตกผลึกความต้องการและสถาปัตยกรรม
   * ใช้ `/plan` เพื่อตรวจสอบแผนการทำงานก่อนลงมือเขียนโค้ด
   * ให้ Agent ลงมือสร้าง ทดสอบใน Terminal และตรวจ UI จริงด้วย `/browser`

> *หมายเหตุ: หากต้องการอ่านแบบสรุปรวบยอดในไฟล์เดียว สามารถดูได้ที่ [antigravity-software-development-guide.md](antigravity-software-development-guide.md)*
