"""多語介面：中文、英文、越南文、印尼文。

介面文字寫在這裡；服務目錄、系所、年級的譯文在 catalog_data/translations.yaml。
系所與年級在設定檔裡一律存中文原值，只有顯示時翻譯，適用對象的比對不受語言影響。
"""
from functools import lru_cache

import yaml

from app.config import CATALOG_DIR
from app.models import ServiceEntry

DEFAULT_LANG = "zh"
LANGUAGES = {"zh": "中文", "en": "English", "vi": "Tiếng Việt", "id": "Bahasa Indonesia"}

# 每個鍵依序為 中、英、越、印尼
_UI: dict[str, tuple[str, str, str, str]] = {
    "app_title": ("校園服務 AI 總機", "Campus Service AI Desk", "Tổng đài AI Dịch vụ Trường", "Pusat Layanan Kampus AI"),
    "settings": ("設定", "Settings", "Cài đặt", "Pengaturan"),
    "dark_mode": ("深色模式", "Dark mode", "Chế độ tối", "Mode gelap"),
    "light_mode": ("淺色模式", "Light mode", "Chế độ sáng", "Mode terang"),
    "send": ("送出", "Send", "Gửi", "Kirim"),
    "try": ("試試看：", "Try:", "Thử:", "Coba:"),
    "example_leave": ("我要請假", "I want to request leave", "Tôi muốn xin nghỉ học", "Saya mau izin tidak kuliah"),
    "example_club": ("我想加入社團", "I want to join a club", "Tôi muốn tham gia câu lạc bộ", "Saya ingin bergabung dengan klub"),
    "example_net": ("宿舍網路被鎖了", "My dorm internet is blocked", "Mạng ký túc xá bị khóa", "Internet asrama saya diblokir"),
    "greeting": (
        "您好，請描述您想辦的事，例如「我要請假」。",
        "Hello! Tell me what you need to do, for example \"I want to request leave\".",
        "Xin chào! Hãy cho tôi biết bạn cần làm gì, ví dụ \"Tôi muốn xin nghỉ học\".",
        "Halo! Ceritakan apa yang ingin Anda urus, misalnya \"Saya mau izin tidak kuliah\".",
    ),
    "setup_skipped": (
        "尚未設定系所與年級，將以通用規定回答；可隨時按「設定」補充。",
        "Department and year are not set, so general rules apply. You can set them any time under \"Settings\".",
        "Chưa chọn khoa và năm học nên sẽ trả lời theo quy định chung. Bạn có thể chọn trong \"Cài đặt\".",
        "Jurusan dan tahun belum diatur, jadi dipakai ketentuan umum. Anda bisa mengisinya di \"Pengaturan\".",
    ),
    "profile_none": ("背景：未設定", "Profile: not set", "Hồ sơ: chưa thiết lập", "Profil: belum diatur"),
    "profile": ("背景：{dept}　{grade}", "{dept} · {grade}", "{dept} · {grade}", "{dept} · {grade}"),
    "searching": ("查詢中", "Searching", "Đang tìm", "Mencari"),
    "error": (
        "查詢時發生錯誤（{error}），請再試一次。",
        "Something went wrong ({error}). Please try again.",
        "Đã xảy ra lỗi ({error}). Vui lòng thử lại.",
        "Terjadi kesalahan ({error}). Silakan coba lagi.",
    ),
    "source": ("判斷來源：{name}", "Answered by: {name}", "Nguồn nhận diện: {name}", "Dikenali oleh: {name}"),
    "keyword": ("關鍵字比對", "keyword matching", "so khớp từ khóa", "pencocokan kata kunci"),
    "degraded": (
        "AI 目前無法使用，已改用關鍵字比對",
        "AI is unavailable; keyword matching was used instead",
        "AI hiện không dùng được; đã chuyển sang so khớp từ khóa",
        "AI sedang tidak tersedia; memakai pencocokan kata kunci",
    ),
    "not_found": (
        "未找到明確對應的服務。可以換個說法描述，或再多說明一點需求。",
        "No matching service was found. Try saying it differently or add a few details.",
        "Không tìm thấy dịch vụ phù hợp. Hãy thử diễn đạt khác hoặc nói rõ hơn.",
        "Layanan yang cocok tidak ditemukan. Coba ungkapkan dengan cara lain atau beri sedikit rincian.",
    ),
    "did_you_mean": ("你是不是要找：", "Did you mean: ", "Có phải bạn muốn tìm: ", "Mungkin maksud Anda: "),
    "also": ("你也可能想問：", "You may also want: ", "Bạn có thể cũng cần: ", "Mungkin juga Anda perlukan: "),
    "suggest": ("建議使用：{name}（{system}）", "Suggested: {name} ({system})", "Gợi ý: {name} ({system})", "Disarankan: {name} ({system})"),
    "unverified_chat": (
        "※ 此條目尚未經人工驗證，請以官方頁面為準。",
        "Note: not yet verified by a person. The official page prevails.",
        "Lưu ý: mục này chưa được người kiểm tra. Hãy lấy trang chính thức làm chuẩn.",
        "Catatan: belum diverifikasi manusia. Halaman resmi yang berlaku.",
    ),
    "unverified": (
        "※ 尚未經人工驗證，請以官方頁面為準。",
        "Not yet verified by a person. The official page prevails.",
        "Chưa được người kiểm tra. Hãy lấy trang chính thức làm chuẩn.",
        "Belum diverifikasi manusia. Halaman resmi yang berlaku.",
    ),
    "translated": (
        "",
        "Translated from Chinese by AI and not yet reviewed. Official pages are mostly in Chinese.",
        "Bản dịch từ tiếng Trung do AI thực hiện, chưa được rà soát. Trang chính thức chủ yếu bằng tiếng Trung.",
        "Diterjemahkan AI dari bahasa Mandarin dan belum ditinjau. Halaman resmi umumnya berbahasa Mandarin.",
    ),
    "detail_title": ("事項詳情", "Details", "Chi tiết", "Rincian"),
    "detail_empty": (
        "找到對應的服務後，步驟、注意事項和官方連結會顯示在這裡。",
        "Once a service is found, its steps, notes and official link appear here.",
        "Khi tìm được dịch vụ, các bước, lưu ý và liên kết chính thức sẽ hiện ở đây.",
        "Setelah layanan ditemukan, langkah, catatan, dan tautan resminya muncul di sini.",
    ),
    "prerequisites": ("事前準備", "Before you start", "Chuẩn bị trước", "Persiapan"),
    "steps": ("步驟", "Steps", "Các bước", "Langkah"),
    "notes": ("注意事項", "Notes", "Lưu ý", "Catatan"),
    "contact": ("聯絡單位", "Contact", "Liên hệ", "Kontak"),
    "open_link": ("開啟官方連結", "Open official page", "Mở trang chính thức", "Buka halaman resmi"),
    "setup_title": ("使用者背景設定", "Your profile", "Thông tin của bạn", "Profil Anda"),
    "setup_intro": (
        "請選擇系所與年級，之後的導引會依此調整。",
        "Choose your department and year so the guidance fits you.",
        "Chọn khoa và năm học để hướng dẫn phù hợp với bạn.",
        "Pilih jurusan dan tahun agar panduan sesuai dengan Anda.",
    ),
    "language": ("語言", "Language", "Ngôn ngữ", "Bahasa"),
    "department": ("系所", "Department", "Khoa", "Jurusan"),
    "grade": ("年級", "Year", "Năm học", "Tahun"),
    "skip": ("略過", "Skip", "Bỏ qua", "Lewati"),
    "ok": ("確定", "OK", "Xác nhận", "Simpan"),
    "ai_settings": ("AI 模型設定…", "AI model settings…", "Cài đặt mô hình AI…", "Pengaturan model AI…"),
    "ai_title": ("AI 模型設定", "AI model settings", "Cài đặt mô hình AI", "Pengaturan model AI"),
    "ai_saved": (
        "AI 設定已儲存到 .env 並套用。",
        "AI settings were saved to .env and applied.",
        "Đã lưu cài đặt AI vào .env và áp dụng.",
        "Pengaturan AI disimpan ke .env dan diterapkan.",
    ),
    "field_provider": ("使用順序", "Provider order", "Thứ tự sử dụng", "Urutan penyedia"),
    "order_azure_first": ("Azure 優先，失敗改用 Ollama", "Azure first, then Ollama", "Azure trước, rồi Ollama", "Azure dulu, lalu Ollama"),
    "order_ollama_first": ("Ollama 優先，失敗改用 Azure", "Ollama first, then Azure", "Ollama trước, rồi Azure", "Ollama dulu, lalu Azure"),
    "order_ollama": ("只用 Ollama", "Ollama only", "Chỉ Ollama", "Hanya Ollama"),
    "order_azure": ("只用 Azure OpenAI", "Azure OpenAI only", "Chỉ Azure OpenAI", "Hanya Azure OpenAI"),
    "order_none": ("不使用 AI（只做關鍵字比對）", "No AI (keyword matching only)", "Không dùng AI (chỉ từ khóa)", "Tanpa AI (hanya kata kunci)"),
    "field_endpoint": ("端點網址", "Endpoint URL", "Địa chỉ endpoint", "URL endpoint"),
    "field_api_key": ("API 金鑰", "API key", "Khóa API", "Kunci API"),
    "show_key": ("顯示金鑰", "Show key", "Hiện khóa", "Tampilkan kunci"),
    "field_deployment": ("部署名稱", "Deployment name", "Tên bản triển khai", "Nama deployment"),
    "field_intent_deployment": ("辨識用部署（選填）", "Intent deployment (optional)", "Bản nhận diện (tùy chọn)", "Deployment intent (opsional)"),
    "field_api_version": ("API 版本", "API version", "Phiên bản API", "Versi API"),
    "field_url": ("伺服器網址", "Server URL", "Địa chỉ máy chủ", "URL server"),
    "field_model": ("模型名稱", "Model name", "Tên mô hình", "Nama model"),
    "field_intent_model": ("辨識用模型（選填）", "Intent model (optional)", "Mô hình nhận diện (tùy chọn)", "Model intent (opsional)"),
    "env_hint": (
        "儲存在本機的 .env。檔案內含金鑰，請勿分享或上傳。",
        "Saved to the local .env file. It contains your key; do not share or upload it.",
        "Lưu vào tệp .env trên máy. Tệp chứa khóa, không chia sẻ hay tải lên.",
        "Disimpan di berkas .env lokal. Berisi kunci; jangan dibagikan atau diunggah.",
    ),
    "save": ("儲存", "Save", "Lưu", "Simpan"),
    "cancel": ("取消", "Cancel", "Hủy", "Batal"),
    "bad_endpoint": (
        "Azure 端點必須以 https:// 開頭。",
        "The Azure endpoint must start with https://.",
        "Endpoint Azure phải bắt đầu bằng https://.",
        "Endpoint Azure harus diawali https://.",
    ),
    "bad_url": (
        "伺服器網址必須以 http:// 或 https:// 開頭。",
        "The server URL must start with http:// or https://.",
        "Địa chỉ máy chủ phải bắt đầu bằng http:// hoặc https://.",
        "URL server harus diawali http:// atau https://.",
    ),
    "save_failed": (
        "無法寫入 .env（{error}）。",
        "Could not write .env ({error}).",
        "Không ghi được .env ({error}).",
        "Tidak bisa menulis .env ({error}).",
    ),
}


def t(lang: str, key: str, **kwargs) -> str:
    """介面文字；不認得的語言退回中文。"""
    index = list(LANGUAGES).index(lang) if lang in LANGUAGES else 0
    text = _UI[key][index]
    return text.format(**kwargs) if kwargs else text


@lru_cache(maxsize=None)
def _load(name: str) -> dict:
    return yaml.safe_load((CATALOG_DIR / name).read_text(encoding="utf-8")) or {}


def tr(text: str, lang: str) -> str:
    """目錄內容的譯文；查不到（含中文介面）就回傳原文。"""
    if lang == DEFAULT_LANG:
        return text
    return _load("translations.yaml").get(text, {}).get(lang) or text


def localize(entry: ServiceEntry, lang: str) -> ServiceEntry:
    """回傳顯示用的譯本；網址、電話、代碼等保持原樣。"""
    if lang == DEFAULT_LANG:
        return entry
    contact = entry.contact
    if contact:
        contact = contact.model_copy(update={"unit": tr(contact.unit, lang)})
    return entry.model_copy(update={
        "name": tr(entry.name, lang),
        "system": tr(entry.system, lang),
        "prerequisites": [tr(x, lang) for x in entry.prerequisites],
        "steps": [tr(x, lang) for x in entry.steps],
        "notes": [tr(x, lang) for x in entry.notes],
        "contact": contact,
    })


def search_terms(entry: ServiceEntry) -> list[str]:
    """各語言的名稱與說法，給關鍵字比對用。"""
    extra = _load("keywords.yaml").get(entry.id, {})
    return [tr(entry.name, "vi"), tr(entry.name, "id"), *extra.get("vi", []), *extra.get("id", [])]
