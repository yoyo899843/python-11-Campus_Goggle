# 校園服務 AI 總機

用一句話說出想辦的事（例如「我要請假」），找到中央大學對應的校內系統、事前準備、辦理步驟、聯絡單位與官方連結。

本工具是 Python（tkinter）桌面程式，只做導引，不取代既有校園系統。

## 功能

- 以自然語言辨識需求，對應到服務目錄中的事項（目前 65 項）
- 右側顯示事項詳情，可一鍵開啟官方連結
- 資訊不足時追問；判斷不出來時列出字詞相近的事項讓使用者自己點選
- AI 無法使用時自動改用關鍵字比對，仍可查詢
- 可設定系所與年級；支援深色／淺色模式
- 介面與事項內容支援中文、English、Tiếng Việt、Bahasa Indonesia，可在右上角或首次設定時切換

## 安裝

需要 Python 3.10 以上（含 tkinter）。

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
```

## 設定 AI 模型

程式啟動時讀取 `.env`。可以在程式裡按「設定 > AI 模型設定」修改，儲存後寫回 `.env` 並立刻套用；
也可以把 `.env.example` 複製成 `.env` 後手動填寫。`.env` 含金鑰，不進版本控制。

AI 依 `LLM_PROVIDERS` 的順序嘗試，前一個失敗就換下一個：

1. **Azure OpenAI**：填入 `AZURE_OPENAI_ENDPOINT`、`AZURE_OPENAI_API_KEY`、`AZURE_OPENAI_CHAT_DEPLOYMENT`
2. **Ollama**（本機）：先安裝 [Ollama](https://ollama.com)，下載模型後把名稱填入 `OLLAMA_CHAT_MODEL`
3. **關鍵字比對**：前兩者都不能用時的最後備援，不需設定

目前開發測試使用 Ollama；Azure OpenAI 接口已保留。

```bash
ollama pull qwen3.5:2b
```

```ini
LLM_PROVIDERS=ollama
OLLAMA_CHAT_MODEL=qwen3.5:2b
```

不建立 `.env` 也能啟動，只是沒有可用的模型時會以關鍵字比對回答。

## 執行

```bash
python main.py          # 一般執行
python main.py --demo   # 示範模式：自動輸入示範句，方便截圖或錄影
```

第一次執行會詢問系所與年級（可略過）。

## 專案結構

```
main.py              進入點
app/
  ai/                意圖辨識、模型備援鏈、關鍵字比對
    prompts/         system prompt
  catalog/           服務目錄載入與驗證
  models/            資料模型（pydantic）
  security/          個資遮蔽
  ui/                tkinter 介面
  config.py          讀取環境變數與 .env
  profile_store.py   系所與年級的本機儲存
catalog_data/
  services/          每個服務事項一個 YAML
  departments.yaml   系所清單
```

`app/browser/`、`app/prefill/` 目前是預留的空目錄。

## 多語

- 介面文字在 `app/i18n.py`。
- 事項內容、系所、年級的譯文在 `catalog_data/translations.yaml`，鍵是中文原文。原文改了就查不到，介面會顯示中文，請同時補上新的譯文。
- 越南文、印尼文的常見說法在 `catalog_data/keywords.yaml`，供關鍵字比對使用。
- 譯文由 AI 產生，尚未經母語者複核，介面上會標示。學校網站多半是中文，所以步驟裡的選單名稱保留中文原字。

## 新增或修改服務事項

在 `catalog_data/services/` 新增一個 YAML 檔：

```yaml
id: example_service          # 小寫英文、數字、底線，不可重複
name: 事項名稱
name_en: Service name
synonyms: [常見說法一, 常見說法二]
system: 對應的校內系統
entry_url: https://example.ncu.edu.tw/
audience: {}                 # 空白 = 全體適用
prerequisites: []
steps:                       # 至少一步
- 第一步
notes: []
sources:                     # 至少一個
- url: https://example.ncu.edu.tw/
contact:
  unit: 承辦單位
  phone: null
  email: null
verified: false              # 人工核對過官方頁面後才改成 true
```

目錄不收特定學年度的時程日期；固定規則與費用可以保留。格式有誤時，程式啟動時會指出是哪個檔案。

## 資料正確性

- 目前所有事項都是 `verified: false`，**尚未經人工複核**，介面上會標示，請以官方頁面為準。
- 事項整理自學校公開網頁，來源見各 YAML 的 `sources`。
- 系所清單匯入自維基百科，可能與學校現況不一致。

## 安全與隱私

- 不蒐集、不儲存帳號密碼；使用者在官方登入頁自行認證。
- 繳費、退選、正式送出等不可逆操作，一律由使用者本人操作。
- 不提供法律、醫療等專業意見。
- 系所、年級與介面設定只存在本機的 `data/`。
- 使用 Azure OpenAI 時，輸入的句子與系所、年級會送到雲端服務。
- 句子送進模型前會遮蔽 Email、身分證與居留證號、卡號、電話、學號等格式固定的資料，以及接在「密碼」「password」後面的字串。**姓名、地址等沒有固定格式的內容不會被遮蔽**，請勿填寫；本工具任何時候都不需要你的密碼。
