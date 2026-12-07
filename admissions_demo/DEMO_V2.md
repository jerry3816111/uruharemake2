# Demo v2：重配音與 1080p 原始操作

2026-12-07，只變更展示製作／錄製規格，不改產品回覆、記憶或研究門檻。

- Before：封存繁中 99.017 秒原片為 1080p、單一 Meijia 中文音軌；日文只有畫面台詞，沒有角色原聲。實作錄影源是 1600×900。
- After：`demo_v2_audio.py` 以原有 2,369 個 H.264 畫面，替換舊中文旁白為 Edge HsiaoChen（−15%），用標準 Nanami 讀出畫面中的五句原日文，兩聲不重疊。另出 37.000 秒精華（2 秒標題＋00:56–01:31）。FFmpeg 音樂基準 11% RMS 振幅、各自頭尾 2 秒淡化。沿用燒入的中文字幕。原片與原實錄 SHA 均未變。
- 錄影：`.venv/product_checks/bin/python -m admissions_demo.live_server --port 7915 --recording-hd` 只切換 Canvas 背板與 MediaRecorder 目標 bitrate，舊預設不變。以 Safari／隔離本機 runtime 實際操作，主場景六輪、獨立偏好寫入一輪、五個未剪 1080p 影音檔（皆靜音）。主工作階段支持同一筆預測；第 4 輪改寫的 `e59afbbe…` 接到第 5 輪英文提問後的日文回答。
- **保留的新反例**：第 6 輪 `What is my favorite board game?` 沒有可用的桌遊偏好，卻日文答路易波士茶。圖上沒有 `reads.kind=used`，因此不能說是已驗證的記憶取用機制本身選錯；目前只能認定可見輸出混淆了主題。可供後續以前瞻同類／跨類問題檢查來源和分類界線。示範案例不是正式證明或模型能力提升。

在 `output/demo_v2_旁白重做` 保留本機新版、精華、逐句腳本及 Pixabay 授權紀錄；`output/demo_raw_重錄` 保留片段與校驗清單。影片、VRM、曲源和隔離日誌不推 Git。驗收：兩支成片與五段原始片完整解碼、FFprobe 核 1920×1080；完整版 H.264 stream hash 與舊版相同；精華 888 frames/24 fps；5 個 demo/projection 測試、JS 語法及 diff check 通過。
