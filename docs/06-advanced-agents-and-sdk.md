# บทที่ 6: เทคนิคขั้นสูง — Subagents, Teamwork, Automation และ Python SDK

## 6.1 การทำงานแบบ Multi-Agent และโหมดพิเศษ

* **Subagents:** ในงานที่แยกส่วนได้อิสระ Agent หลักสามารถเรียกใช้ Subagent เพื่อแยก Context การทำงาน (เช่น `research` สำหรับค้นคว้าข้อมูลโค้ดเบสขนาดใหญ่โดยไม่ให้รกบริบทหลัก หรือ `browser` สำหรับทดสอบ UI)
* **`/teamwork`:** เหมาะกับโปรเจกต์ขนาดใหญ่ที่ต้องการให้ทีม Agent หลายตัวช่วยกันทำงานหลายด้านพร้อมกัน
* **`/boost`:** เปิดใช้เมื่อเจอโจทย์เขียนโค้ดหรือวิจัยที่ซับซ้อนมาก ต้องการการคิดเชิงกลยุทธ์หลายมุมมองและการตรวจสอบความถูกต้องอย่างเข้มข้น
* **`/goal`:** ใช้เมื่อต้องการให้ Agent ทำงานระยะยาวต่อเนื่องอย่างละเอียดจนกว่าเป้าหมายที่ตั้งไว้จะสำเร็จครบถ้วน

---

## 6.2 การตั้งเวลาทำงานอัตโนมัติ (Scheduled Tasks)

คุณสามารถใช้คำสั่ง `/schedule` หรือเมนู **Scheduled Tasks** ใน Sidebar ของ Antigravity App เพื่อสร้างงานอัตโนมัติ:
* **Timer (One-shot):** ตั้งเวลานับถอยหลังเพื่อแจ้งเตือนหรือรันงานครั้งเดียว
* **Cron Job (Recurring):** ตั้งรอบเวลาการทำงานซ้ำด้วย Cron Expression (เช่น รันตรวจสอบโค้ดหรือสรุปงานทุกเช้า)

---

## 6.3 การใช้งาน Antigravity Python SDK

สำหรับนักพัฒนาที่ต้องการนำความสามารถของ Antigravity Agent ไปฝังใน Python Pipeline, สคริปต์อัตโนมัติ หรือระบบทดสอบของตนเอง

### การติดตั้ง (ต้องใช้ Python 3.10+)
```sh
pip install google-antigravity
export GEMINI_API_KEY="your_api_key_here"
```
> *หมายเหตุ: แนะนำให้ติดตั้งผ่าน `pip` เสมอ เพื่อให้ได้รับ Runtime Binary ที่มากับ Wheel ของระบบปฏิบัติการนั้น ๆ*

### ตัวอย่างการสร้างและรัน Agent แบบ Async
```python
import asyncio
import sys
from google.antigravity import Agent, LocalAgentConfig, CapabilitiesConfig

async def main():
    # ค่าเริ่มต้น Agent จะทำงานในโหมด Read-only เพื่อความปลอดภัย
    # ส่ง CapabilitiesConfig() เพื่อเปิดใช้งานเครื่องมือแก้ไขไฟล์และรันคำสั่ง
    config = LocalAgentConfig(
        system_instructions="You are an expert assistant for codebase navigation.",
        capabilities=CapabilitiesConfig(),
    )

    async with Agent(config) as agent:
        response = await agent.chat("Write a short python script to list files.")

        # Stream คำตอบแบบเรียลไทม์
        async for token in response:
            sys.stdout.write(token)
            sys.stdout.flush()
        print()

if __name__ == "__main__":
    asyncio.run(main())
```

### การดักฟัง Thoughts และ Tool Calls
```python
# ดูลำดับความคิด (Thinking deltas)
async for thought in response.thoughts:
    print(f"[Thinking] {thought}")

# ดูการเรียกใช้เครื่องมือของ Agent
async for call in response.tool_calls:
    print(f"[Executing Tool] {call.name} with args: {call.args}")
```

ดูรายละเอียดเพิ่มเติมได้ที่ Repository ทางการ: [google-antigravity/antigravity-sdk-python](https://github.com/google-antigravity/antigravity-sdk-python)

---

[← บทที่ 5: การปรับแต่งโปรเจกต์และ MCP](05-customization-and-mcp.md) | [กลับหน้าสารบัญ](../README.md) | [บทถัดไป: บทที่ 7 ตารางสรุปคีย์ลัดและคำสั่งสำคัญ →](07-cheat-sheet.md)
