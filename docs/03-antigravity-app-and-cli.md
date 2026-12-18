# บทที่ 3: คู่มือ Antigravity App และ Antigravity CLI (`agy`)

## 3.1 Antigravity App (Desktop Command Center)

**Antigravity App** เป็นแอปพลิเคชันเดสก์ท็อปสำหรับควบคุมและสั่งงาน Agent แบบขนานหลายโปรเจกต์โดยไม่ต้องผูกติดกับหน้าต่าง IDE เดียว

### โครงสร้างหน้าจอหลัก

#### 1. แถบด้านซ้าย (Left-hand Sidebar)
* **New Conversation:** เปิดห้องสนทนาใหม่เพื่อสั่งงาน Agent
* **Projects:** จัดการและสลับระหว่าง Workspace หรือ Repository ต่าง ๆ
* **Scheduled Tasks:** สร้างและติดตามงานตั้งเวลาอัตโนมัติ ทั้งแบบทำซ้ำ (Cron) และแบบนับถอยหลังครั้งเดียว (Timer)
* **Plugins:** มี 2 แท็บหลัก คือ **Marketplace** (ค้นหาส่วนเสริม) และ **Installed** (จัดการ Plugins, Skills & Rules, Custom Agents และ MCP Servers)
* **Settings:** ตั้งค่าโมเดล, นโยบายความปลอดภัย (Global & Project-level), การแจ้งเตือน, ธีม และดูสถานะโควตาใน **Models & Usage**

#### 2. พื้นที่สนทนาหลัก (Chat Canvas)
* **Slash Commands (`/`):** พิมพ์ `/` เพื่อเรียกใช้ Workflow หรือโหมดการทำงานพิเศษของ Agent (เช่น `/plan`, `/browser`, `/teamwork`, `/schedule`)
* **`@` Mentions:** พิมพ์ `@` เพื่อแนบบริบทเข้าสู่ข้อความโดยตรง ได้แก่:
  * ไฟล์และโฟลเดอร์ (Files & Folders)
  * บทสนทนาก่อนหน้า (Previous Conversations)
  * เทอร์มินัล (Terminal Sessions)
  * กฎของโปรเจกต์ (Rules)
  * เครื่องมือภายนอก (MCP Servers/Tools)
* **Media Uploads:** ลากวาง (Drag-and-drop) หรือ Paste รูปภาพและไฟล์ลงในช่องแชทเพื่อให้ Agent วิเคราะห์ประกอบการทำงาน

#### 3. แผงเสริมด้านขวา (Auxiliary Pane)
แสดงสถานะการทำงานแบบเรียลไทม์แยกตามหมวดหมู่ ได้แก่ **Subagents**, **Background Tasks**, **Artifacts** (เอกสารแผนงาน/รายงาน), **Files Changed** (ไฟล์ที่ถูกแก้) และ **Terminals**

---

## 3.2 Antigravity CLI (`agy`)

**Antigravity CLI (`agy`)** เหมาะสำหรับนักพัฒนาที่ชอบความเร็วใน Terminal หรือทำงานผ่าน SSH / Remote Environment

### การเริ่มต้นใช้งานและยืนยันตัวตน
1. เปิด Terminal แล้วพิมพ์ `agy`
2. ในครั้งแรก ระบบจะให้เลือกวิธี Sign-in:
   * **Continue with Google** (Personal Google Account หรือ Google Workspace)
   * **Use enterprise SSO** (Workforce Identity Federation)
   * **Google Cloud Project** (Gemini Enterprise หรือ Pay As You Go)

### คำสั่งพื้นฐานใน CLI
* `agy --help` — ดู Flags และ Subcommands ทั้งหมดจาก Command line
* `/help` — (เมื่ออยู่ใน TUI) ดู Slash Commands ทั้งหมดที่ใช้งานได้
* `/usage` — ดูสรุปโควตาการใช้งานของแพ็กเกจปัจจุบัน
* `/credits` — จัดการ AI Credits *(เฉพาะบัญชีบุคคล Google One เท่านั้น; บัญชี Workspace จัดการผ่าน Gemini Admin Console)*
* `Ctrl+D Ctrl+D` หรือ `/exit` หรือ `/quit` — ออกจากโปรแกรม

### การตั้งค่า CLI
ไฟล์ตั้งค่าหลักของ CLI อยู่ที่ `~/.gemini/antigravity-cli/settings.json` (ดูรายละเอียด Keys และ Options ทั้งหมดได้ที่ `https://antigravity.google/docs/cli/reference.md`)

---

[← บทที่ 2: Antigravity IDE และ Extensions](02-antigravity-ide.md) | [กลับหน้าสารบัญ](../README.md) | [บทถัดไป: บทที่ 4 เวิร์กโฟลว์พัฒนาซอฟต์แวร์เต็มรูปแบบ →](04-full-sdlc-workflow.md)
