# 雙 port 抓資料：監控與錯誤統計

## 已幫你執行的指令

- **背景已啟動**（若兩邊伺服器當時都 502，程序會很快結束並寫入 log）。
- 指令等同：
  ```powershell
  cd c:\Users\kevin\Desktop\Procedura
  $env:PROCEDURA_AGENT_URL = "wss://vt.vm.scorchedserver.com:33001"
  uv run python collect_worldstates.py --phase2-dual-ports -o raw_phase2.json --phase2-samples 100
  ```

## 中斷後資料會保留

- 每成功一筆就寫入對應 JSON，**不會等全部跑完才存**。
- 若連線中斷或你手動中斷，已抓到的筆數會留在：
  - `raw_phase2_33001.json`
  - `raw_phase2_33002.json`

## 即時監控進度

1. **進度檔（建議）**  
   ```powershell
   Get-Content c:\Users\kevin\Desktop\Procedura\collect_progress.json
   ```
   - 會看到每個 port 的：`current` / `total`、`collected`、以及 `stats`（success、各類 error）。
   - 可每隔幾秒重跑一次看更新。

2. **即時看 log 最後幾行**  
   ```powershell
   Get-Content c:\Users\kevin\Desktop\Procedura\collect_process_log_*.txt -Wait -Tail 20
   ```
   - 若有多個 log 檔，把 `*.txt` 換成實際檔名。

3. **看已抓筆數**  
   ```powershell
   (Get-Content c:\Users\kevin\Desktop\Procedura\raw_phase2_33001.json | ConvertFrom-Json).Count
   (Get-Content c:\Users\kevin\Desktop\Procedura\raw_phase2_33002.json | ConvertFrom-Json).Count
   ```

## 錯誤統計（精確分類）

Summary 與 `collect_progress.json` 裡的 `stats` 會包含：

| 欄位 | 說明 |
|------|------|
| `success` | 成功取得並寫入的筆數（類同 HTTP 200） |
| `malformed_json` | 回傳內容不是合法/預期結構 |
| `error_502` | HTTP 502 / WebSocket 502 |
| `error_500` | HTTP 500 |
| `error_503` | HTTP 503 |
| `error_timeout_ack` | 等 ack 逾時 |
| `error_timeout_final` | 等最終結果逾時 |
| `error_connection` | 連線被拒、連線錯誤等 |
| `error_other` | 其他未歸類錯誤 |
| `server_error` | 以上所有錯誤加總 |

## 之後要再跑一次（兩倍結果：33001 + 33002 各 100 筆）

```powershell
cd c:\Users\kevin\Desktop\Procedura
$env:PROCEDURA_AGENT_URL = "wss://vt.vm.scorchedserver.com:33001"
Start-Process -NoNewWindow uv -ArgumentList "run", "python", "collect_worldstates.py", "--phase2-dual-ports", "-o", "raw_phase2.json", "--phase2-samples", "100" -RedirectStandardOutput "collect_stdout.txt" -RedirectStandardError "collect_stderr.txt"
```

- 輸出：`raw_phase2_33001.json`、`raw_phase2_33002.json`  
- Log：`collect_process_log_YYYYMMDD_HHMMSS.txt`  
- 進度：`collect_progress.json`
