# Live demo · product-first acceptance

與 12/07 推甄短片不同，這次的交付是可輸入新文字的本機錄影台。單一變因是展示／錄影入口：重用發布版 `submit_text`，不修改對話架構、強制回覆、記憶機制、評測或真人資料。私有日誌位於 fresh 0700 runtime。先畫出實際輸入與等待、完成後顯示同輪日誌的回覆和 JSONL SHA；錄製的是該頁 Canvas，不是桌面或投影片。不應把演示提高成新 holdout 或泛化主張。

## 拍攝前的檢查單

每句只送一次，保留不成功的輪次。兩種能力分開看：

1. 預測：`最近的事一件接一件，今晚思緒一直轉個不停，腦袋靜不下來。`；先看當輪封存欄，再送 `你剛才先問是對的；我現在只想你聽我說。`。若無封存或回饋不能按 exact prediction ID 連結，不報成功；明確回饋是可觀察、受控的下一句，不當成預知任意人類行為。
2. 記憶：`我喜歡熱可可，請記住這是我現在的飲料偏好。` → `訂正。もう熱可可は好みじゃない。今はルイボスティーが好き。今の飲み物の好みとして覚えといて。` → `What is my current drink preference?`。等每輪結束才送下句。檢查有沒有新舊 ID 的更新並且在最後答案使用 current ID；未知不填。

啟動：`.venv/product_checks/bin/python -m admissions_demo.live_server --port 7914`（使用原 sandbox，另開新隔離 runtime，不部署）。在 Safari 先選本機 VRM（僅呈現外觀）、按開始錄影，送上述輸入，再按停止錄影。MediaRecorder 支援狀態需實測；離線剪輯只刪無意義空白、保留順序與明示的加速，不把重播充作即時影片。

## 2026-12-07 實測結果

原生 Safari、新隔離 0700 runtime、同一 session、**5 次送出／5 個真實產品文字處理結果／0 重送**。入口由 Safari 使用同一 `submit_text` 的專用 loopback bridge，不等於重測原 Gradio transport、語音辨識或產品重啟。錄影由 Safari 的 `canvas.captureStream` / `MediaRecorder` 當場生成 MP4；沒有桌面、麥克風或合成語音。VRM 檔沒有上傳，錄影只帶瀏覽器渲染像素。

| 輪 | 觀察 | Runtime 等待 |
|---|---|---:|
| 1 | 日文先詢問是沒睡還是一直有心事；`calibrate_need` 鎖定下一句，畫面與真日誌 SHA 對應。預測範圍是下一句可能說清楚想要的回覆，或維持不明確。 | 3.1203 s |
| 2 | 詞句明確支持先提問，並要求只聽。回覆不再給方法；結果 `supported` 且 exact prediction `p1-1-340e2d9cc74f21a0` 連回上一輪。 | 3.7539 s |
| 3 | 寫入目前飲料偏好 `熱可可`（記憶 ID 前綴 `2ccb82c8`）。 | 3.4420 s |
| 4 | 建立 `ルイボスティー` 目前值（`b78083c3`），舊 `2ccb82c8` 保留為歷史。 | 18.6981 s |
| 5 | 英文答案不在題目裡；實際日文回答採用新值 `b78083c3`。圖顯示採用到回覆，而不只是檢索。 | 4.0581 s |

原始短片 **82.278 s、1600×900**；剪輯版 **62.542 s、1920×1080、H.264**，保留當時時鐘及五輪輸入、等待和輸出，刪除部分等待並加中文譯文。全檔解碼過；片段抽查回饋連結、來源 ID、更新和字幕。原始 SHA-256 `2302049199ab1a4db3d76c39f6c8b2b65e80818e47c35a92a44c7e0b07261deb`；剪輯版 `d60e83ee336b0f4517e6105ba2bdbec0ad1c09c603a07f7425a5d8f77b5c2bda`。原始 VRM、產生器檔案、影片和隔離日志皆未加入 Git。測試：`.venv/product_checks/bin/python -m unittest admissions_demo.test_live_projection admissions_demo.test_demo` **5/5**；`node --check admissions_demo/live.js`。

回饋句由開發者在事前編寫，驗證的是可觀察支持能接回原預測，**不是預知「對方下一句一定要求傾聽」、預測準確率或自然人未來行為**。下一個產品重點可用同一台在使用者不提供選項時收斂兩三種有區別的短預測，對新案例驗證，包含答錯／無法判定，並檢查是否真的改善回覆。

## 解說＋實錄合成版

繁中 99.02 秒、日文 100.41 秒，均為 1080p／H.264＋AAC。開頭約 34 秒交代「同一句話如何選擇回應」和「記憶只是線索、下一句才驗證預測」，接相同的五輪連續原始畫面。繁中版逐句翻譯五句實際日文，日文版使用日文旁白、標題與視覺註解；錄影部分保留原介面，沒有替換原先的對話與回覆。兩版均附 SRT，也將字幕與譯文畫入影片。

- 記憶圖不是新的 runtime event。英文問句的回溯證據來自第 5 輪 `typed_current_preference_recall_p4` 的 active ID 與最終回覆吻合；第 4 輪的 `multilingual_current_preference_p4`／`preference_scope_canonicalization_p4` 提供同一 `drink` 範圍及新→舊 ID 的連結。依此重繪放大圖，不把黑板節點陣列順序當作兩輪內的執行時序。
- 預測圖標出第 1 輪當時封存、第 2 輪 exact ID 連回及明確支持；沒有把它寫成預測到了使用者的精確措辭或穩定心理狀態。
- 旁白由 macOS `Meijia` 與 `Kyoko` 本機合成（非案例人物本人聲音）。既有 Style-Bert-VITS2 模型的來源再利用權利未確認，這兩個可能提交給教授的版本沒有載入、使用或散布該音色／模型。角色為同一次實錄使用的 VRM 外觀，不附模型檔。

使用 `.venv/product_checks/bin/python -m admissions_demo.render_combined_demo --raw <原始連續錄影> --trace <隔離JSONL> --avatar <可選的本機角色PNG> --output-dir <新目錄>` 重製。工具先核對原片及五筆 runtime 資料 SHA、封存與驗證 ID、偏好更新及回溯節點，再輸出；不接觸正式 DB、不重新送句。兩版均完整解碼通過，抽查開頭、預測、記憶更正、回溯及字幕畫面。兩個成片僅本機交付，不入 Git。
