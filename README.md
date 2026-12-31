# Universal Downloader

โปรแกรมโหลดและแปลงวิดีโอ เสียง และภาพ ใช้ภายใน Originals Studio (Windows และ Mac)

วิธีติดตั้งและใช้งาน: [อ่านก่อนติดตั้ง.txt](อ่านก่อนติดตั้ง.txt)

## อัปเดต

ทุกเครื่องที่ติดตั้งไว้ (2.5.0 ขึ้นไป) อ่าน `updates/latest.json` จาก branch `main` แล้วอัปเดตเอง อย่าลบหรือย้ายโฟลเดอร์ `updates` และ repo นี้ต้องเป็น public

ปล่อยเวอร์ชันใหม่:

1. แก้โค้ดใน `app` แล้วเพิ่มเลขเวอร์ชันใน `app/loader/__init__.py`
2. `python3 build/publish.py updates "มีอะไรใหม่" "ข้อสอง"`
3. commit แล้ว push ขึ้น `main`

## โฟลเดอร์

- `app` ตัวโปรแกรม (`loader` คือ Python, `web` คือหน้าจอ, `install` คือตัวติดตั้งของ Mac)
- `build` สร้าง Setup.exe ของ Windows, zip และเวอร์ชันอัปเดต
- `tests` ชุดทดสอบ
- `updates` เวอร์ชันที่ทุกเครื่องจะได้รับ
