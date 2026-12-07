# UruhaBrain

## UruhaBrain 介紹影片

[![UruhaBrain 介紹影片，點擊前往 YouTube 播放](https://i.ytimg.com/vi/A373QmH9jaI/hqdefault.jpg)](https://www.youtube.com/watch?v=A373QmH9jaI)

[▶ 在 YouTube 觀看介紹影片](https://www.youtube.com/watch?v=A373QmH9jaI)


**English summary.** UruhaBrain is a personal, locally runnable, traceable cognitive dialogue system and research platform, written in Python. It splits a conversational turn into a rule/LLM-based "left brain" (meaning, boundaries, reply planning), a three-layer memory system (knowledge / episodes / wisdom, stored in ChromaDB), and a "right brain" (a Qwen-based model that renders the plan as natural Japanese in the style of the reference character 一ノ瀬うるは). The repository also contains the experiment code, pre-registrations, datasets and written reports produced while evaluating it. It is a research prototype, not a finished product. Large model weights, the Style-Bert-VITS2 TTS install and the memory database are not included.

作者：張恩瑞（Jerry Chang）

---

## 這是什麼

UruhaBrain 是一個**可在個人電腦本機執行、可追溯**的認知型對話系統，同時也是一個研究平台。它不是把一個角色 prompt 丟給單一語言模型，而是把每一輪對話拆成可檢查的中間狀態：語意與語用理解、記憶、候選行動，以及最後的角色口吻表達。

以公開資料中的一ノ瀬うるは作為第一個 reference-person（參考人物）個案；她是研究對象，不是架構本身，系統也不應冒充本人。

> 目前定位為「具研究證據的進階原型」。依 2026-09-27 專案成果報告：系統已能在個人電腦上執行並展示，但「優於強 baseline 的長期個體行為模型」這項主張的證據仍不足，跨來源的未來預測也尚未穩定重現。

## 主要功能

- **左腦（Left Brain）**：語意理解、規則路由、邊界判斷與回覆意圖規劃（`uruha_brain_mac.py`、`uruha_leftbrain_rules.py`）。左腦呼叫本機 Ollama 的 `qwen2.5:7b`。
- **記憶系統（Memory）**：以 ChromaDB 持久化，區分知識（`knowledge`）、經歷（`episodes`）與抽象經驗（`wisdom`），並有來源追溯、更正與跨 process 回溯相關模組（`uruha_memory_runtime.py`、`uruha_memory_validity.py`、`memory_*.py`）。
- **右腦（Right Brain）**：在左腦決定內容之後，把它轉寫成自然日文、符合角色口吻；基底模型預設為 `Qwen/Qwen2.5-7B-Instruct`，搭配 LoRA 微調（`train_uruha_*.py`）。支援中／英／日輸入。
- **Web 介面（Uruha Memory Observatory）**：以 Gradio 實作，含 Chat 與 Architecture 分頁，並可檢視規劃／回覆除錯資訊、認知軌跡（Cognitive Trace）、記憶檢視與人工標註（`uruha_web_ui.py`）。
- **語音（選用）**：Whisper 語音辨識（預設 `turbo`）與 Style-Bert-VITS2 語音合成（`uruha_senses.py`、`start_uruha_live.py`）。
- **評測與研究流程**：大量 `audit_*`、`eval_*`、`run_*`、`analyze_*`、`test_*` 腳本，搭配預先註冊（preregistration）設定、資料集與報告，用來做時間切分、同模型 baseline、消融與介入實驗。

## 研究結果（摘自成果報告，非本 repo 自動重現的保證）

- 在 PUB benchmark 的 T13 指示語子集上，同一個 `qwen3.5:9b`，300 個未參與開發的案例中，「語用分解」正確率 68.7%、一般深思 52.7%，成對差 +16.0 個百分點（95% 信賴區間 +7.0 到 +25.0，McNemar p=0.000794）。這只支持特定指示語判斷的改善，**不能外推為整體理解能力**。
- 後續的跨來源前瞻未來預測沒有穩定重現優勢；成果報告把這個負結果明列為目前的限制。

更完整的系統說明見 [`uruhabrain_system_paper_zh.md`](uruhabrain_system_paper_zh.md)（[PDF](uruhabrain_system_paper_zh.pdf)）。該文描述雙腦系統與 prompt-only 基線的比較，文中的路徑與數字對應撰寫當時的版本。

## 技術棧

- Python
- [Ollama](https://ollama.com/)（以 OpenAI 相容 API 連線 `http://localhost:11434/v1`，左腦使用 `qwen2.5:7b`）
- PyTorch、Hugging Face `transformers`、`peft`（LoRA）
- ChromaDB（向量記憶）
- Gradio（Web 介面）
- OpenAI Python 套件（作為本機 Ollama 的客戶端）、`colorama`
- 選用：`openai-whisper`、Style-Bert-VITS2

## 目錄結構

| 路徑 | 內容 |
|---|---|
| `uruha_brain_mac.py` | 主系統 `UruhaBrainV4_Mac`：左腦、記憶管理、右腦 |
| `uruha_web_ui.py` | Gradio Web 介面 |
| `start_uruha_live.py`、`uruha_senses.py` | 語音即時模式（Whisper + Style-Bert-VITS2） |
| `uruha_*.py`、`rightbrain_*.py`、`memory_*.py` | 記憶、人格、語用、右腦表達等功能模組 |
| `train_*.py` | 右腦 LoRA／偏好最佳化訓練腳本 |
| `audit_*.py`、`eval_*.py`、`run_*.py`、`analyze_*.py`、`test_*.py` | 評測、稽核、實驗與測試腳本 |
| `configs/` | 預先註冊與實驗設定 |
| `datasets/` | 開發／holdout 資料集（含 `human_blind/` 盲評原始輸入） |
| `reports/` | 實驗報告與結果 |
| `analysis/` | 分析工具與部分原始輸出 |
| `docs/`、`models/`、`output/pdf/` | 文件、小型選擇器設定、產出的 PDF 報告 |

## 如何執行

本 repo 沒有提供 `requirements.txt`，也**不含**模型權重（`.safetensors`、`.bin` 等）、`Style-Bert-VITS2/` 與記憶資料庫；以下只是依程式碼整理的大致流程，並非保證一鍵可跑。

```bash
# 1. 安裝並啟動 Ollama，下載左腦模型
ollama pull qwen2.5:7b

# 2. 安裝依賴（依各腳本的 import 自行補齊）
pip install torch transformers peft chromadb gradio openai colorama

# 3. 啟動 Web 介面（預設 http://127.0.0.1:7860）
python uruha_web_ui.py
```

- 可用環境變數調整：`URUHA_WEB_HOST`、`URUHA_WEB_PORT`、`URUHA_RIGHT_BRAIN_BASE_MODEL`、`URUHA_WHISPER_MODEL`、`URUHA_WHISPER_DEVICE`。
- 右腦的 LoRA 權重需自行訓練或另行取得（見 `train_uruha_all_linear.py` 等腳本）。
- 語音即時模式（`python start_uruha_live.py`）另需自行安裝 Whisper 與 Style-Bert-VITS2。
