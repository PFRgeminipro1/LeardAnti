# คู่มือการพัฒนาซอฟต์แวร์เต็มรูปแบบด้วย Google Antigravity

คู่มือฉบับนี้รวบรวมแนวทางการใช้งาน **Google Antigravity** (ทั้ง **Antigravity App**, **Antigravity IDE**, **IDE Extensions**, และ **Antigravity CLI**) เพื่อพัฒนาซอฟต์แวร์แบบครบวงจร ตั้งแต่การวางแผน ออกแบบ เขียนโค้ด ทดสอบ ดีบัก ไปจนถึงการทำงานแบบทีมและระบบอัตโนมัติ

---

## สารบัญ

1. [ภาพรวมระบบนิเวศของ Antigravity](#1-ภาพรวมระบบนิเวศของ-antigravity)
2. [การเลือกใช้โมเดล AI ให้เหมาะกับงาน](#2-การเลือกใช้โมเดล-ai-ให้เหมาะกับงาน)
3. [การเตรียมโปรเจกต์และความปลอดภัยก่อนเริ่มงาน](#3-การเตรียมโปรเจกต์และความปลอดภัยก่อนเริ่มงาน)
4. [วงจรการพัฒนาซอฟต์แวร์เต็มรูปแบบ (End-to-End SDLC)](#4-วงจรการพัฒนาซอฟต์แวร์เต็มรูปแบบ-end-to-end-sdlc)
5. [เทคนิคการทำงานขั้นสูง (Subagents, Teamwork และ Automation)](#5-เทคนิคการทำงานขั้นสูง-subagents-teamwork-และ-automation)
6. [การปรับแต่งโปรเจกต์ด้วย Rules, Skills, Plugins และ MCP](#6-การปรับแต่งโปรเจกต์ด้วย-rules-skills-plugins-และ-mcp)
7. [ตารางสรุปคีย์ลัดและคำสั่งสำคัญ (Cheat Sheet)](#7-ตารางสรุปคีย์ลัดและคำสั่งสำคัญ-cheat-sheet)
8. [แหล่งอ้างอิงเพิ่มเติม](#8-แหล่งอ้างอิงเพิ่มเติม)

---

## 1. ภาพรวมระบบนิเวศของ Antigravity

Antigravity มีเครื่องมือหลักให้เลือกใช้ตามลักษณะงานและบัญชีที่ใช้งาน:

| เครื่องมือ | ลักษณะเด่น | เหมาะกับใคร / งานแบบไหน |
| :--- | :--- | :--- |
| **Antigravity App** | แอปเดสก์ท็อปสำหรับควบคุมและสั่งงาน Agent แบบขนานหลายงาน มี Sidebar จัดการโปรเจกต์, Scheduled Tasks, Plugins/MCP และ Auxiliary Pane (Subagents, Background Tasks, Artifacts, Files Changed, Terminals) | งานออกแบบระบบ งานหลายขั้นตอน การรัน Agent หลายตัวพร้อมกัน และผู้ใช้บัญชี Personal, Google Workspace, Team, PAYG และ Enterprise |
| **Antigravity IDE** | โปรแกรมเขียนโค้ดแบบ Standalone (สร้างบนพื้นฐาน VS Code) ที่ฝัง AI ไว้ใน Editor โดยตรง เช่น Tab, Inline Command, Code Lenses และ Visual Diff | การลงมือเขียน แก้ไข และรีวิวโค้ดในไฟล์โดยตรง *(รองรับ Personal Google Account)* |
| **IDE Extensions** | ส่วนขยายสำหรับ Editor ยอดนิยม ได้แก่ VS Code, JetBrains, Android Studio, Visual Studio, Zed, Xcode และ Eclipse | ผู้ที่ต้องการใช้ Editor เดิมของตนเองร่วมกับความสามารถของ Antigravity |
| **Antigravity CLI (`agy`)** | อินเทอร์เฟซผ่าน Terminal น้ำหนักเบา รวดเร็ว ตั้งค่าได้ที่ `~/.gemini/antigravity-cli/settings.json` | งานสั่งการเร็ว ๆ ผ่าน Terminal, สคริปต์ หรือสภาพแวดล้อมที่ไม่มี GUI |
| **Antigravity Python SDK** | ไลบรารี Python สำหรับควบคุมและสร้าง Orchestration ของ Agent แบบโปรแกรมมิ่ง | การสร้างระบบอัตโนมัติหรือเชื่อมต่อ Agent เข้ากับ Workflow ของทีม |

---

## 2. การเลือกใช้โมเดล AI ให้เหมาะกับงาน

การเลือกโมเดลให้ตรงกับความยากง่ายของงานช่วยให้ได้ทั้งคุณภาพและความเร็วที่เหมาะสม:

* **Gemini 4 Neon ("Neon"):** โมเดลหลักด้านการคิดวิเคราะห์เชิงลึก (Flagship reasoning model) ปรับระดับการคิด (Thinking Level) ได้ทั้ง `Low`, `Medium`, `High` และ `Extra` (`xhigh`) เหมาะกับงานวางสถาปัตยกรรม แก้บั๊กซับซ้อน หรือรีแฟกเตอร์ใหญ่
* **Gemini 4 Carbon ("Carbon"):** โมเดลระดับ Frontier สำหรับงานพัฒนาซอฟต์แวร์ขั้นสูง
* **Gemini 4 Hydrogen ("Hydrogen"):** โมเดลความเร็วสูง ใช้งานได้ทุกแพ็กเกจ เหมาะกับงานทั่วไป ถาม-ตอบ หรือแก้โค้ดย่อย
* **Orchestrator:** โหมดจับคู่โมเดลวางแผน (เช่น Neon หรือ Carbon) เข้ากับโมเดลลงมือทำที่เร็วกว่า (เช่น Hydrogen) เพื่อให้ได้ทั้งความรอบคอบและความเร็ว

> *หมายเหตุ: สิทธิ์การใช้งานแต่ละโมเดลขึ้นอยู่กับแพ็กเกจของคุณ (เช่น Free, Google AI Plus/Pro/Ultra, Team, Pay-As-You-Go หรือ Enterprise)*

---

## 3. การเตรียมโปรเจกต์และความปลอดภัยก่อนเริ่มงาน

ก่อนให้ Agent ลงมือแก้ไขโค้ดจริง ควรตั้งค่าความปลอดภัยและสิทธิ์การเข้าถึงให้เรียบร้อยในเมนู **Settings** (ตั้งค่าได้ทั้งระดับ **Global** และ **Project-level** โดยการตั้งค่าระดับ Project จะมีผลเหนือ Global เมื่อเปิดโปรเจกต์นั้น):

1. **Tool Execution Policy (นโยบายการรันคำสั่ง Terminal):**
   * `always-proceed` — รันคำสั่งอัตโนมัติทันที
   * `request-review` — ขออนุมัติจากผู้ใช้ก่อนรันคำสั่ง
   * `strict` — เข้มงวดสูงสุดในการตรวจสอบก่อนรัน
   * `proceed-in-sandbox` — รันอัตโนมัติเฉพาะภายใต้ Sandbox
2. **Terminal Sandbox:** เปิดใช้งานเพื่อให้ Agent รันคำสั่งในสภาพแวดล้อมที่จำกัดขอบเขต ลดความเสี่ยงต่อระบบหลัก
3. **Non-Workspace File Access:** กำหนดสิทธิ์การอ่าน/เขียนไฟล์นอกโฟลเดอร์โปรเจกต์ (`allow`, `ask`, `deny`)
4. **Internet Access Policy & Browser Allowlist:** ควบคุมการเข้าถึงอินเทอร์เน็ต (`allow`, `ask`, `deny`) และกำหนดโดเมนที่อนุญาต/ห้ามเข้าถึงสำหรับเครื่องมือ Browser
5. **Command Allowlist / Denylist:** ระบุคำสั่ง Terminal ที่อนุญาตให้รันได้เสมอ หรือบล็อกไม่ให้รันเด็ดขาด

---

## 4. วงจรการพัฒนาซอฟต์แวร์เต็มรูปแบบ (End-to-End SDLC)

### ระยะที่ 1: วิเคราะห์ความต้องการและวางแผน (Planning & Design)

1. **ตกผลึกการตัดสินใจทางเทคนิคด้วย `/grill-me`:**
   หากโจทย์ยังไม่ชัดเจน ใช้ `/grill-me` เพื่อให้ Agent ช่วยซักถามและไล่เรียงประเด็นสำคัญ (เช่น โครงสร้างข้อมูล, API Contract, การจัดการ Auth, Edge Cases) ก่อนเริ่มเขียนโค้ด
2. **วางแผนเป็นขั้นตอนด้วย `/plan` หรือ Planning Mode:**
   ให้ Agent สร้างแผนการดำเนินงาน (Plan Artifact) ที่ระบุไฟล์ที่จะสร้าง/แก้ และขั้นตอนการทำงาน คุณสามารถตรวจสอบ ปรับแก้ และกดอนุมัติก่อนที่ Agent จะลงมือทำจริง

---

### ระยะที่ 2: พัฒนาโค้ดและสร้างฟีเจอร์ (Coding & Implementation)

#### การทำงานผ่าน Chat Canvas (ใน Antigravity App และ IDE)
* **ดึงบริบทด้วย `@` Mention:** พิมพ์ `@` เพื่อแนบไฟล์, โฟลเดอร์, บทสนทนาก่อนหน้า, Terminal Session, Rules หรือ MCP Servers/Tools เข้ามาในคำสั่ง
* **แนบภาพและสื่อ (Media Uploads):** ลากวางหรือ Paste รูปภาพ (เช่น UI Mockup, Wireframe, Screenshot ของ Error) ลงในช่องแชทเพื่อให้ Agent ใช้ประกอบการเขียนโค้ด

#### การทำงานในหน้า Editor ของ Antigravity IDE
* **Antigravity Tab (ช่วยเขียนอัตโนมัติ):**
  * **Autocomplete & Supercomplete:** เสนอโค้ดต่อจากเคอร์เซอร์ รวมถึงแนะนำการแก้/ลบโค้ดหลายบรรทัดในหน้าต่างลอย
  * **Tab to Jump:** คาดเดาตำแหน่งถัดไปที่คุณจะแก้ไข แล้วให้กด `Tab` เพื่อกระโดดไปจุดนั้นทันที
  * **Tab to Import:** เพิ่มคำสั่ง `import` ที่ด้านบนไฟล์ให้อัตโนมัติเมื่อเรียกใช้ไลบรารีใหม่
* **Inline Command (`Ctrl + I` / `⌘ + I`):**
  * **แก้โค้ดเฉพาะจุด:** ลากคลุมโค้ดที่ต้องการ แล้วกด `Ctrl + I` (Windows/Linux) หรือ `⌘ + I` (macOS) เพื่อสั่ง Refactor, เพิ่ม Docstring หรือแก้ไขเฉพาะส่วนที่เลือก
  * **สร้างโค้ดใหม่:** กด `Ctrl + I` / `⌘ + I` ตรงบรรทัดว่างเพื่อสั่งสร้างโค้ดใหม่ตรงจุดนั้น
* **Inline Code Lenses:** กดปุ่มคำสั่งด่วนเหนือชื่อฟังก์ชันหรือคลาส เช่น `Refactor`, `Write Tests`, `Explain Code`
* **Visual Diff Overlays:** ตรวจดูการแก้ไขที่ AI เสนอด้วยแถบสีเขียว/แดงในไฟล์จริง และเลือก Accept หรือ Reject ได้ทีละจุด

---

### ระยะที่ 3: ทดสอบ ตรวจสอบ และดีบัก (Testing & Verification)

1. **รัน Test และ Build ผ่าน Terminal:**
   ให้ Agent รันชุดคำสั่งทดสอบ (เช่น Unit Tests, Integration Tests, Linter, Type Checker) หากพบข้อผิดพลาด Agent จะอ่านผลลัพธ์และแก้ไขโค้ดซ้ำจนกว่าจะผ่าน
2. **Diagnostic Auto-Fix (ใน Antigravity IDE):**
   เมื่อมีเส้นหยักแจ้งเตือน Error หรือ Warning ในไฟล์ หรือในแท็บ **Problems** สามารถสั่งให้ AI แก้ไขจุดนั้นได้โดยตรง
3. **ทดสอบเว็บแอปจริงด้วย `/browser`:**
   สำหรับโปรเจกต์ Frontend หรือ Full-stack Web App สามารถใช้ `/browser` เพื่อส่ง Browser Subagent ไปเปิดหน้าเว็บจริง (เช่น `http://localhost:3000`) คลิกปุ่ม กรอกฟอร์ม ตรวจสอบ Console/UI State และรายงานผลกลับมา

---

### ระยะที่ 4: สรุปผลและตรวจสอบไฟล์ที่เปลี่ยนแปลง (Review)

ใน **Antigravity App** คุณสามารถตรวจสอบความคืบหน้าและผลลัพธ์ทั้งหมดได้จาก **Auxiliary Pane** ทางด้านขวา:
* **Artifacts:** ดูเอกสารแผนงาน รายงานสรุป และเอกสารประกอบต่าง ๆ
* **Files Changed:** ตรวจสอบรายการไฟล์ทั้งหมดที่ถูกสร้างหรือแก้ไข
* **Terminals / Background Tasks:** ติดตามคำสั่งที่กำลังรันอยู่เบื้องหลัง

---

## 5. เทคนิคการทำงานขั้นสูง (Subagents, Teamwork และ Automation)

เมื่อโปรเจกต์มีขนาดใหญ่หรือซับซ้อนขึ้น สามารถใช้ความสามารถด้าน Multi-Agent และ Automation ดังนี้:

* **Subagents & `/teamwork`:** แบ่งงานใหญ่ให้ Agent หลายตัวทำงานคู่ขนานกัน (เช่น แยกฝั่ง Backend, Frontend, Database Migration และ Test Suite) เพื่อลดเวลารอและแยกบริบทให้สะอาด
* **`/boost`:** ใช้เมื่อเจอโจทย์เขียนโค้ดหรือวิจัยที่ซับซ้อน ต้องการการคิดเชิงลึก การวางแผนเชิงกลยุทธ์ และตรวจสอบความถูกต้องอย่างเข้มข้น
* **`/goal`:** ใช้กับภารกิจระยะยาวที่ต้องการให้ Agent ทำงานต่อเนื่องอย่างละเอียดจนกว่าจะบรรลุเป้าหมายครบถ้วน
* **Scheduled Tasks (`/schedule`):** ตั้งเวลาให้ Agent ทำงานอัตโนมัติในพื้นหลัง ทั้งแบบทำซ้ำตามรอบเวลา (Cron) และแบบตั้งเวลานับถอยหลังครั้งเดียว (Timer)

---

## 6. การปรับแต่งโปรเจกต์ด้วย Rules, Skills, Plugins และ MCP

เพื่อให้ Antigravity เข้าใจบริบทและมาตรฐานของทีมคุณโดยไม่ต้องอธิบายซ้ำทุกครั้ง:

1. **Workspace-Scoped Customizations (`.agents/`):**
   สร้างโฟลเดอร์ `.agents/` ไว้ที่รูทของโปรเจกต์ เพื่อเก็บ:
   * **Rules:** กฎการเขียนโค้ด, Tech Stack, Naming Conventions และข้อควรระวังของโปรเจกต์
   * **Custom Skills:** คู่มือขั้นตอนการทำงานเฉพาะทางของโปรเจกต์
2. **Plugins Marketplace:**
   เปิดแท็บ **Plugins** ใน Sidebar (ใน App) เพื่อค้นหาและติดตั้ง Plugin สำเร็จรูป (เช่น Cloud, Database, Design Tools, Productivity) รวมถึงจัดการ **Skills & Rules**, **Custom Agents** และ **MCP Servers** ในแท็บ **Installed**
3. **Model Context Protocol (MCP):**
   เชื่อมต่อ Antigravity เข้ากับเครื่องมือภายนอกหรือฐานข้อมูลขององค์กรผ่าน MCP Server (กำหนดค่าใน `mcp_config.json` หรือติดตั้งผ่าน Plugin)
4. **จดจำแนวทางที่แก้ปัญหาสำเร็จด้วย `/learn`:**
   เมื่อคุณสอนหรือปรับแก้พฤติกรรมของ Agent จนได้ผลลัพธ์ที่พอใจ สามารถใช้ `/learn` เพื่อบันทึกแนวทางนั้นไว้ใช้ในงานถัดไป

---

## 7. ตารางสรุปคีย์ลัดและคำสั่งสำคัญ (Cheat Sheet)

### คีย์ลัดใน Antigravity IDE
| คีย์ลัด | การทำงาน |
| :--- | :--- |
| `Tab` | ยอมรับคำแนะนำโค้ดทั้งหมด (Autocomplete / Supercomplete / Jump / Import) |
| `Ctrl + →` / `⌘ + →` | ยอมรับคำแนะนำโค้ดทีละคำ |
| `Esc` | ยกเลิกคำแนะนำโค้ด |
| `Ctrl + I` / `⌘ + I` | เปิด Inline Command เพื่อสั่งแก้หรือสร้างโค้ดเฉพาะจุด |

### Slash Commands ยอดนิยมใน Chat Canvas
| คำสั่ง | หน้าที่ |
| :--- | :--- |
| `/plan` | วางแผนการทำงานเป็นขั้นตอนก่อนลงมือแก้ไขจริง |
| `/grill-me` | ช่วยซักถามเพื่อตกผลึกดีไซน์และข้อกำหนดทางเทคนิค |
| `/browser` | สั่งเปิดและโต้ตอบกับเว็บแอปจริงผ่านเบราว์เซอร์ |
| `/teamwork` | ระดมทีม Agent หลายตัวช่วยกันทำงานโปรเจกต์ใหญ่ |
| `/boost` | โหมดคิดเชิงลึก วางแผนหลายมุมมอง และตรวจสอบเข้มข้น |
| `/goal` | ทำงานระยะยาวต่อเนื่องจนกว่าจะบรรลุเป้าหมาย |
| `/schedule` | ตั้งเวลาทำงานอัตโนมัติ (Cron หรือ Timer) |
| `/learn` | บันทึกความรู้หรือแนวทางแก้ไขที่เพิ่งตกลงกันไว้ใช้ในอนาคต |
| `/compact` | สรุปและบีบอัดบริบทการสนทนาเมื่อแชทยาวเกินไป |

### คำสั่งพื้นฐานใน Antigravity CLI (`agy`)
| คำสั่ง | หน้าที่ |
| :--- | :--- |
| `agy` | เปิดใช้งาน Antigravity CLI |
| `agy --help` | ดูตัวเลือกและ Subcommands ทั้งหมด |
| `/help` | ดู Slash Commands ทั้งหมดใน CLI |
| `/usage` | ตรวจสอบโควตาการใช้งานของแพ็กเกจปัจจุบัน |
| `Ctrl+D Ctrl+D` หรือ `/exit` | ออกจากโปรแกรม CLI |

---

## 8. แหล่งอ้างอิงเพิ่มเติม

* **หน้าหลักและเอกสารทางการ:** [antigravity.google](https://antigravity.google)
* **รายละเอียดโมเดล AI:** `https://antigravity.google/docs/models.md`
* **แพ็กเกจและโควตา:** `https://antigravity.google/docs/plans.md`
* **คู่มือ CLI ฉบับเต็ม:** `https://antigravity.google/docs/cli/reference.md`
* **Antigravity Python SDK:** `https://github.com/google-antigravity/antigravity-sdk-python`
