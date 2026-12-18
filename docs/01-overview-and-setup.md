# บทที่ 1: ภาพรวมระบบ บัญชี โมเดล AI และความปลอดภัย

## 1.1 เครื่องมือในระบบนิเวศของ Google Antigravity

Google Antigravity เป็นแพลตฟอร์มพัฒนาซอฟต์แวร์แบบ AI-First ที่ประกอบด้วยหลายพื้นผิวการทำงาน (Surfaces) เพื่อให้คุณเลือกใช้ได้ตามสถานการณ์:

| เครื่องมือ | ลักษณะการทำงาน | บัญชีที่รองรับ |
| :--- | :--- | :--- |
| **Antigravity App** | แอปเดสก์ท็อป (Electron) ศูนย์บัญชาการสำหรับรันและติดตาม Agent หลายตัวแบบขนาน จัดการโปรเจกต์ Plugins และงานตั้งเวลา | Personal Google Account, Google Workspace (Team, PAYG, Starter), GCP PAYG, Gemini Enterprise |
| **Antigravity IDE** | โปรแกรมเขียนโค้ด Standalone (สร้างบนพื้นฐาน VS Code) ที่รวม AI เข้ากับหน้า Editor โดยตรง | Personal Google Account *(ไม่รองรับ Workspace / Enterprise)* |
| **IDE Extensions** | ส่วนขยายสำหรับ Editor ยอดนิยม: VS Code, JetBrains, Android Studio, Visual Studio, Zed, Xcode, Eclipse | รองรับตามระบบ Extension และบัญชีที่กำหนด |
| **Antigravity CLI (`agy`)** | อินเทอร์เฟซแบบ Terminal น้ำหนักเบา รวดเร็ว เหมาะกับงานสคริปต์และ Command-line | Personal Google Account, Workspace, Enterprise SSO, GCP PAYG / Gemini Enterprise |
| **Antigravity Python SDK** | ไลบรารี Python สำหรับสร้างและควบคุม Agent แบบโปรแกรมมิ่ง | ใช้ร่วมกับ API Key (`GEMINI_API_KEY`) |

---

## 1.2 ประเภทบัญชีและแพ็กเกจ (Accounts & Plans)

### บัญชีบุคคล (Personal Google Account)
* **Free / Google AI Plus:** มีโควตาพื้นฐานรายสัปดาห์ เหมาะสำหรับเริ่มต้นใช้งาน (ค่าเริ่มต้นใช้โมเดล Gemini 4 Hydrogen)
* **Google AI Pro / Google AI Ultra (แบบชำระเงิน):** มีโควตารอบ 5 ชั่วโมงและรายสัปดาห์ เข้าถึงโมเดล **Gemini 4 Neon**, **Carbon**, **Hydrogen** และโมเดลจากพาร์ทเนอร์ รวมถึงสามารถใช้ AI Credits เพิ่มเติมได้เมื่อเกินโควตา

### บัญชีองค์กร (Google Workspace & Enterprise)
* **Antigravity Starter Quota:** บัญชี Workspace ที่ยังไม่ได้กำหนดสิทธิ์ Team หรือ PAYG จะได้รับโควตาเริ่มต้นแบบจำกัด
* **Team Standard / Team Premium (Gemini for business):** แพ็กเกจสำหรับทีม (1–200 ที่นั่ง) โควตาคิดตามรายที่นั่งและใช้ร่วมกันระหว่างผลิตภัณฑ์ Gemini for business กับ Antigravity *(ไม่ใช้ระบบรีเซ็ต 5 ชม./รายสัปดาห์แบบบัญชีบุคคล)*
* **Workspace Pay-As-You-Go (PAYG):** คิดค่าบริการตามการใช้งานจริง (Per-token) ผ่าน Workspace AI Credits ที่ผู้ดูแลระบบเปิดใช้งานใน Gemini Admin Console (`gemini.admin.google.com`)
* **Google Cloud Project PAYG & Gemini Enterprise:** เชื่อมต่อผ่านโปรเจกต์ Google Cloud เพื่อควบคุมสิทธิ์ Billing และข้อกำหนดระดับองค์กร

---

## 1.3 การเลือกใช้โมเดล AI (Models & Thinking Levels)

* **Gemini 4 Neon ("Neon"):** โมเดลหลักสำหรับการคิดวิเคราะห์เชิงลึก (Reasoning) รองรับระดับการคิด (`Thinking Level`) 4 ระดับ ได้แก่ `Low`, `Medium`, `High` และ `Extra` (`xhigh`) เหมาะกับงานออกแบบระบบ แก้ปัญหาซับซ้อน และรีแฟกเตอร์ขนาดใหญ่
* **Gemini 4 Carbon ("Carbon"):** โมเดลระดับ Frontier สำหรับงานวิศวกรรมซอฟต์แวร์ขั้นสูง
* **Gemini 4 Hydrogen ("Hydrogen"):** โมเดลความเร็วสูงที่ใช้งานได้ในทุกแพ็กเกจ เหมาะกับงานทั่วไป งานที่ต้องการคำตอบไว หรืองานแก้ไขย่อย
* **Orchestrator:** โหมดที่จับคู่โมเดลวางแผน (เช่น Neon หรือ Carbon) เข้ากับโมเดลลงมือทำที่เร็วกว่า (เช่น Hydrogen) เพื่อให้ได้ทั้งคุณภาพการวางแผนและความเร็วในการปฏิบัติงาน

---

## 1.4 การตั้งค่าความปลอดภัยและสิทธิ์ (Permissions & Sandbox)

ใน **Settings** คุณสามารถกำหนดนโยบายได้ทั้งระดับ **Global** (มีผลทุกโปรเจกต์) และ **Project-Level** (มีผลเฉพาะโปรเจกต์ที่เปิดอยู่ และมีลำดับความสำคัญเหนือ Global):

1. **Tool Execution Policy:** ควบคุมการรันคำสั่ง Terminal ของ Agent
   * `always-proceed` — รันคำสั่งอัตโนมัติโดยไม่ต้องถาม
   * `request-review` — หยุดขออนุมัติจากผู้ใช้ก่อนรันคำสั่ง
   * `strict` — ตรวจสอบเข้มงวดก่อนรันคำสั่ง
   * `proceed-in-sandbox` — อนุญาตให้รันอัตโนมัติเฉพาะเมื่ออยู่ใน Sandbox
2. **Terminal Sandbox:** จำกัดขอบเขตการรันคำสั่งให้อยู่ในสภาพแวดล้อม Sandbox เพื่อความปลอดภัยของเครื่อง
3. **Non-Workspace File Access:** ควบคุมการอ่าน/เขียนไฟล์ที่อยู่นอกโฟลเดอร์โปรเจกต์ (`allow`, `ask`, `deny`)
4. **Internet Access Policy:** ควบคุมการส่งคำขอออกอินเทอร์เน็ต (`allow`, `ask`, `deny`)
5. **Permission Grants & Allowlist/Denylist:**
   * **Command Allowlist / Denylist:** กำหนดคำสั่ง Terminal ที่อนุญาตเสมอหรือห้ามรันเด็ดขาด
   * **Browser Allowlist:** จำกัดโดเมนที่ Browser Subagent สามารถเปิดเข้าไปทดสอบได้

---

[← กลับหน้าสารบัญ](../README.md) | [บทถัดไป: บทที่ 2 คู่มือ Antigravity IDE →](02-antigravity-ide.md)
