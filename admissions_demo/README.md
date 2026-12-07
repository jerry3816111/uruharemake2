# UruhaBrain｜碩士班推甄展示

六章互動網頁與約 100 秒的短片，給第一次接觸專案的觀眾。網頁可點章節、用左右鍵，或按自動播放；點證據連結可對照裁切過的 Safari 原始截圖。對話是 **M34 實測紀錄回放，不是即時聊天或新模型實驗**。日文沿用實測原句，中文是譯文；影片旁白是本機臺灣華語合成語音，不是角色或真人的聲音。

## 建置與開啟網頁

使用既有工作樹 `.venv/product_checks` 的 Python（Pillow）和 `node_modules` 中的固定版本 esbuild、Three.js、three-vrm。無須啟動 UruhaBrain、Ollama 或資料庫。從 repository 根目錄執行，`build` 要求全新的輸出目錄：

```sh
.venv/product_checks/bin/python admissions_demo/prepare_demo.py build output/admissions-web
```

可在 Finder 開啟 `output/admissions-web/index.html`，或啟動只綁 IPv4 loopback 的預覽（Ctrl+C 停止）：

```sh
.venv/product_checks/bin/python admissions_demo/prepare_demo.py serve output/admissions-web --port 7913
```

在展示頁按「載入本機 VRM」並選擇合法可用的 `.vrm`。瀏覽器直接解析本機檔，拒絕外部相依資源；模型未打包，照片與私人原始對話不會從此伺服器送出。3D 角色沒有接入語音、動作決策或實驗；無 WebGL 時也可以看完整敘事。

## 重製影片（macOS）

如要加入角色，可將預覽啟動命令加上 `--capture <新檔案.png>`，載入 VRM 再點「匯出本機影片用角色圖」。這個模式才允許同源、含 session token 的單次 loopback POST，只接收固定尺寸 PNG，存為 0600，絕不接受原始 VRM。重製時自行確認角色與配件的使用及傳播權；預覽、截圖、原檔、成片都不應加入 Git。

```sh
.venv/product_checks/bin/python admissions_demo/render_frames.py --output-dir output/admissions-frames --avatar <角色PNG>
.venv/product_checks/bin/python admissions_demo/render_video.py --frames output/admissions-frames --output output/UruhaBrain_demo.mp4 --burn-captions
```

不帶 `--avatar` 可做無角色版。影片以 FFmpeg 輸出 1080p H.264/AAC；`--burn-captions` 把繁中字幕畫入畫面，另外仍輸出同名 SRT。旁白以 macOS `say` 的 `Meijia`（zh-TW）離線合成。影片內建章節，可直接投影，不依賴網頁或模型。

## 內容來源與驗收邊界

- 對話：`analysis/m34_counterfactual_pragmatic_branch_acceptance_2026-08-25.md`。原始截圖只使用事先核對的裁切區域，不露出瀏覽器網址、分頁或帳號資訊。
- 300 題比較：`analysis/m15_deixis_confirmation_report_2026-08-17.md` 與同名結果 JSON。畫面呈現 158/300 與 206/300，並標記成本、信賴區間和只驗證窄題型。
- 50 輪腳本：`analysis/v2_22_memory_remediation_comparison_acceptance_2026-08-14.md`。只有五個真生成檢查點；與看完整對話的同模型都是 4/5。12 輪重啟展示另來自 P4-S。
- 慢路徑反例：`analysis/p4_reviewer_japanese_counterfactual_result_2026-10-28.md`。37.2387 秒未交付所求第一步，不能當作實用建議通過。

本目錄只增加推甄展示與重製工具，不改產品或評測程式、原始證據、資料庫、實驗門檻或長期研究狀態；未做陌生觀眾人評。
