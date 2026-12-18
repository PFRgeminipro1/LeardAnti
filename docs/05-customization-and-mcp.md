# บทที่ 5: การปรับแต่งโปรเจกต์ด้วย Rules, Skills, Plugins, Hooks และ MCP

ระบบ Customization ของ Antigravity ช่วยเปลี่ยน AI จากผู้ช่วยทั่วไปให้กลายเป็นผู้เชี่ยวชาญเฉพาะทางที่เข้าใจมาตรฐานและเครื่องมือของโปรเจกต์คุณ

---

## 5.1 เปรียบเทียบประเภทของ Customization

| ประเภท | ไฟล์ / โฟลเดอร์ | ขอบเขตการทำงาน | เหมาะกับงานแบบไหน |
| :--- | :--- | :--- | :--- |
| **Rules** | `GEMINI.md`, `AGENTS.md`, `.agents/rules/*.md` | Contextual / Hierarchical | บังคับใช้สไตล์การเขียนโค้ด ข้อห้าม API และกติกาประจำโปรเจกต์ |
| **Skills** | `skills/<name>/SKILL.md` | On-Demand (โหลดเมื่อจำเป็น) | สอนขั้นตอนการทำงานหลายสเต็ป (Runbooks / Workflows) |
| **Plugins** | `plugins/<name>/plugin.json` | Bundle | รวม Skills, Rules และ MCP Configs ไว้เป็นแพ็กเกจเดียว |
| **Hooks** | `hooks.json` | Lifecycle Event | รันสคริปต์/คำสั่งอัตโนมัติในจังหวะสำคัญ (เช่น ก่อนรัน Tool) |
| **MCP Servers** | `mcp_config.json` | Tool Integration | เชื่อมต่อ Agent เข้ากับบริการภายนอก ฐานข้อมูล หรือ API เฉพาะทาง |

---

## 5.2 ตำแหน่งที่ Antigravity ค้นหาและลำดับความสำคัญ

### ตำแหน่งการค้นหา (Discovery Locations)
1. **Workspace Customizations (เฉพาะโปรเจกต์):** โฟลเดอร์ `.agents/` (หรือ `.agent/`, `_agents/`, `_agent/`) ที่รูทโปรเจกต์ — *แนะนำให้ Commit ขึ้น Git เพื่อแชร์กับทุกคนในทีม*
2. **Hierarchical Rules & Skills:** ไฟล์ `GEMINI.md`, `AGENTS.md`, `.agents/rules/*.md`, `.agents/rules.json`, `.agents/skills/*/SKILL.md`, `.agents/skills.json` โดยระบบจะไล่โหลดจากโฟลเดอร์ที่กำลังทำงานอยู่ขึ้นไปจนถึง Repository Root
3. **Global Configuration (เฉพาะเครื่องคุณ):** `~/.gemini/config/` มีผลกับทุกโปรเจกต์บนเครื่อง

### ลำดับความสำคัญเมื่อชื่อซ้ำกัน (Priority Order จากสูงไปต่ำ)
1. **Workspace Project** (จาก CWD ขึ้นไปยัง Root)
2. **Declared Configurations** (ระบุไว้ใน `skills.json` หรือ `plugins.json` ของ Workspace)
3. **Global Discovery** (`~/.gemini/config/`)
4. **Built-in Customizations** (Skills มาตรฐานที่ติดมากับแอป)
5. **Global Declared Configurations** (ไฟล์ JSON ระดับ Global)

---

## 5.3 กลไกการโหลดแบบประหยัด Context (Progressive Disclosure)

เพื่อไม่ให้ Context Window เต็มเร็วเกินไป:
* **Skills:** จะส่งเฉพาะ *ชื่อ* และ *คำอธิบายสั้น ๆ* เข้าไปในบริบทเริ่มต้น เนื้อหาฉบับเต็มใน `SKILL.md` จะถูกอ่านก็ต่อเมื่อ Agent หรือผู้ใช้เรียกใช้งาน Skill นั้นจริง ๆ
* **Rules:** กฎที่ตั้งค่าเป็น `always_on` เท่านั้นที่จะถูกโหลดตลอดเวลา ส่วนกฎแบบ `trigger: model_decision` จะถูกโหลดเมื่อเกี่ยวข้องกับงานตรงหน้า
* **Deduplication:** ระบบป้องกันการโหลดไฟล์ Rules ซ้ำซ้อนในเทิร์นเดียวกัน

---

## 5.4 การเชื่อมต่อเครื่องมือภายนอกด้วย Plugins และ MCP

1. **ติดตั้งผ่าน Plugins Marketplace:**
   ใน Antigravity App เปิดแถบ **Plugins > Marketplace** เพื่อค้นหาและติดตั้งส่วนเสริมสำหรับบริการยอดนิยม (เช่น GitHub, Figma, Notion, Supabase, Cloudflare, Vercel, Google Workspace ฯลฯ)
2. **เชื่อมต่อ Custom MCP Server:**
   กำหนดค่าใน `mcp_config.json` เพื่อให้ Agent เรียกใช้ Tools หรืออ่าน Resources จากระบบภายในขององค์กรได้โดยตรง

> *หมายเหตุ: หากสร้าง Plugin ใหม่ที่ปิดไว้ตั้งแต่ต้น หรือเพิ่ม Remote MCP Server ที่ต้อง Login ใน `mcp_config.json` อาจต้องกด Refresh UI หรือรีสตาร์ทแอปเพื่อให้แสดงผลในรายการ*

---

[← บทที่ 4: เวิร์กโฟลว์พัฒนาซอฟต์แวร์เต็มรูปแบบ](04-full-sdlc-workflow.md) | [กลับหน้าสารบัญ](../README.md) | [บทถัดไป: บทที่ 6 เทคนิคขั้นสูงและ Python SDK →](06-advanced-agents-and-sdk.md)
