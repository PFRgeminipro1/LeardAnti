# บทที่ 2: คู่มือการใช้งาน Antigravity IDE และ IDE Extensions

**Antigravity IDE** คือโปรแกรมเขียนโค้ดแบบ Standalone (สร้างบน VS Code) ที่ออกแบบมาให้ AI ทำงานร่วมกับคุณได้ในทุกจังหวะของการเขียนโค้ด

> **หมายเหตุ:** Antigravity IDE รองรับการใช้งานด้วย **Personal Google Account** เท่านั้น หากคุณใช้บัญชีองค์กร (Google Workspace, Team, PAYG, Enterprise) แนะนำให้ใช้ **Antigravity App**, **Antigravity CLI**, หรือ **Antigravity IDE Extensions** แทน

---

## 2.1 รูปแบบการทำงานร่วมกับ AI 3 ระดับ (Core AI Modalities)

### ระดับที่ 1: Passive — Antigravity Tab (ช่วยเขียนอัตโนมัติขณะพิมพ์)
ระบบคาดเดาเจตนาถัดไป (Next-intent prediction) ที่ทำงานด้วยปุ่มเดียว:
* **Autocomplete:** เสนอโค้ดต่อจากตำแหน่งเคอร์เซอร์อัตโนมัติโดยอ้างอิงจากไฟล์ที่เปิดอยู่ โค้ดรอบข้าง ผลลัพธ์ใน Terminal และ Clipboard (เลือกเปิด/ปิดได้)
* **Supercomplete:** แนะนำการแก้ไขโค้ดขนาดใหญ่ขึ้น (รวมถึงการลบหรือปรับแก้หลายบรรทัด) ผ่านหน้าต่างลอย
* **Tab to Jump:** คาดเดาตำแหน่งถัดไปที่คุณควรย้ายเคอร์เซอร์ไปแก้ และให้กด `Tab` เพื่อกระโดดไปจุดนั้นทันที
* **Tab to Import:** เมื่อคุณพิมพ์เรียกใช้ไลบรารีหรือโมดูลใหม่ ระบบจะเพิ่มคำสั่ง `import` ที่ด้านบนของไฟล์ให้อัตโนมัติ

**คีย์ลัดควบคุม Tab:**
* `Tab` — ยอมรับคำแนะนำทั้งหมด
* `Ctrl + →` (Windows/Linux) หรือ `⌘ + →` (macOS) — ยอมรับคำแนะนำทีละคำ
* `Esc` — ยกเลิกคำแนะนำ

### ระดับที่ 2: Instructive — Inline Command (`Ctrl + I` / `⌘ + I`)
เหมาะกับการสั่งงานเฉพาะจุดในไฟล์ที่กำลังเปิดอยู่:
* **Targeted Edits:** ลากคลุมบล็อกโค้ดที่ต้องการ แล้วกด `Ctrl + I` (หรือ `⌘ + I`) จากนั้นพิมพ์คำสั่ง เช่น `"ช่วย refactor ฟังก์ชันนี้ให้รองรับ async"`, `"เพิ่ม error handling"`, หรือ `"เขียน JSDoc อธิบายพารามิเตอร์"` AI จะแก้ไขเฉพาะส่วนที่คลุมไว้เท่านั้น
* **Code Generation:** กด `Ctrl + I` / `⌘ + I` โดยไม่ต้องคลุมโค้ด เพื่อสั่งสร้างฟังก์ชันหรือโค้ดชุดใหม่ตรงตำแหน่งเคอร์เซอร์

### ระดับที่ 3: Collaborative — Sidebar Chat & Agent Mode
แผงควบคุมด้านข้างสำหรับงานที่ต้องใช้การวิเคราะห์หลายไฟล์หรือรันคำสั่งจริง:
* **Sidebar Chat:** ใช้ถาม-ตอบ อธิบายโค้ด หรือปรึกษาโครงสร้างระบบ
* **Planning Mode:** สั่งให้ Agent วางแผนการทำงานเป็นขั้นตอนให้คุณตรวจสอบและปรับแก้ก่อนลงมือแก้ไขไฟล์จริง
* **Agent Mode:** ให้ Agent เป็นคู่หูเขียนโปรแกรมที่สามารถอ่าน/เขียนไฟล์หลายไฟล์, รันคำสั่งใน Terminal (เช่น Build, Test), ค้นหาข้อมูลบนเว็บ และเรียกใช้เครื่องมือ MCP

---

## 2.2 ฟีเจอร์ช่วยทำงานในหน้า Editor (Editor UI Integrations)

1. **Inline Code Lenses:**
   ปุ่มคำสั่งลัดที่ปรากฏเหนือชื่อฟังก์ชันหรือคลาสโดยตรง เช่น `Refactor`, `Write Tests`, `Explain Code` ช่วยให้เรียกใช้ Agent กับจุดนั้นได้ในคลิกเดียว
2. **Visual Diff Overlays:**
   เมื่อ AI เสนอการแก้ไขโค้ด หน้า Editor จะแสดงแถบเปรียบเทียบสีเขียว (เพิ่ม) และสีแดง (ลบ) ในไฟล์จริง เพื่อให้คุณตรวจทานและกด Accept หรือ Reject ได้ทันที
3. **Diagnostic Auto-Fix:**
   เมื่อโค้ดมีเส้นหยักแจ้งเตือน Error จาก Compiler หรือ Lint Warning รวมถึงรายการในแท็บ **Problems** คุณสามารถสั่งให้ Agent สร้างและนำวิธีแก้ไขมาใช้ได้โดยตรง

---

## 2.3 การปรับแต่งระดับ Workspace ใน IDE

เมื่อเปิดโปรเจกต์ใน Antigravity IDE ระบบจะค้นหาและโหลดการตั้งค่าจากโฟลเดอร์ `<project-root>/.agents/` โดยอัตโนมัติ (เช่น Rules, Custom Skills และ Plugins ประจำโปรเจกต์)

---

## 2.4 การใช้งานผ่าน IDE Extensions (สำหรับ Editor อื่น)

หากคุณถนัดใช้ Editor เดิมของตนเอง Antigravity มี Extension อย่างเป็นทางการให้ติดตั้งบน:
* **Visual Studio Code**
* **JetBrains IDEs**
* **Android Studio**
* **Visual Studio**
* **Zed**
* **Xcode**
* **Eclipse**

ดูรายละเอียดการติดตั้งและความสามารถล่าสุดของแต่ละ Extension ได้ที่ `https://antigravity.google/docs/ide/extensions.md`

---

[← บทที่ 1: ภาพรวมและความปลอดภัย](01-overview-and-setup.md) | [กลับหน้าสารบัญ](../README.md) | [บทถัดไป: บทที่ 3 Antigravity App และ CLI →](03-antigravity-app-and-cli.md)
