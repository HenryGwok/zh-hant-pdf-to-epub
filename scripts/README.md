# 處理流程與設定

入口為`zsh scripts/run.sh status`；直接使用Python時，須有requirements.txt所列依賴。環境提供pdftoppm作完整頁渲染，macOS提供Swift／Vision／WebKit。Java與EPUBCheck由config/tools.json定位，換機核對實際可用性。OCR／渲染Swift原始碼保留；編譯輸出放work/bin，不保存舊書快取。

## 設定與來源

`inspect --render`盤點完整PDF並產生每頁候選圖／尺寸及待核對幾何；`init`只從模板建立未初始化book.json。沒有PDF或配置未完成，ocr、prepare、build及release均會拒絕。正式設定必須綁定本書source_sha256、活動規格hash、語言、授權範圍、區段及逐頁幾何。幾何的reviewer／時間／證據與實際圖像hash均須由真正來源觀察提供，程式不自動填PASS。

sections每項包含唯一ASCII id、原印title、pdf_start、pdf_end及可選role（如toc），按閱讀順序完整覆蓋當次範圍。navigation為經來源核定的巢狀樹，每項含title、target及children；target含section_id及可選paragraph_id，註釋區使用kind=notes，且須恰有一個項目位於所屬篇章之下，不能省略或升到同級。正文標題以heading1至heading6明記，副題用subtitle；不從局部OCR rank推全書層級。正文完整標題樹與側欄顯示深度分開維護；側欄預設最多兩級、書內目錄最多三級（依TASK_SPEC最新補充）。正式build須有book.navigation_policy指向已核定的策略，含max_depth、獨立來源標題清冊與章末註釋父項；深層細目只保留正文，在navigation_omissions逐項記錄原因／來源證據。

config/note_systems.json按模板建立，完成盤點才設status=reviewed；沒有註釋也須明記空systems及本書hash。每個system含id、numbering（preserve或chapter_continuous）及label_template（{n}或[{n}]）。不同note_type分開映射，沒有固定註號外形或數量。config/presentation.json只列核定目錄頁碼刪除範圍及實際收錄目的地；題名中的年代／序號不得當頁碼移除。

## 實際來源答案與兩輪封存

`ocr`僅使用zh-Hant＋en-US與關閉語言校正的Vision。`prepare`輸出未分類OCR單元、整頁overlay及ocr_draft，不能視為文字、段界或墨跡PASS。

依source_answer.template.json，在真正查看來源後填入答案。每個lines單元含line_id（p加實際PDF頁及唯一後綴）、text、bbox、role、paragraph_id、join_before、note_references；引文另含quote_id，詩行可用source_role_subtype=verse及實際verse_indent。段內邊界可手動拆成精確單元，勿把OCR行當語義最小單位。排除區需具體理由；每個註號含offset、marker、唯一reference_id與target_id，不能用字串第一次出現猜位置。每條notes含id、note_type、source_markers、完整unit_ids及label_range（line_id、start、end），同註跨頁保留完整單元清單，只在起始頁登記該note。

執行`python scripts/record_source_pass.py answer.json`記錄不可覆寫答案；`python scripts/seal_source_pass.py 1`須覆蓋全部當次頁；第二輪在第一輪封存之後重新看來源，再封存stage 2。腳本只接收觀察者明確輸入，不生成實際看圖聲明。

依source_review.template.json建立qa/reconciliation/final.json，綁定兩輪seal hash、實際來源複核、全局標題及逐頁墨跡。文字／角色／段界／空格等差異在unit_decisions指定final_values、reason、evidence（原頁image_sha256、bbox）；不同分／合inventory須在inventory_alignment覆蓋兩輪所有ID並列final_units／必要final_notes。空拉丁字母接縫及非句末新段的特例也須有來源裁決。不改寫封存答案。

`finalize`按兩輪獨立答案及裁決產生正式GT；`source-check`重新由原觀察重建期望資料，與GT／hash比較。`build`只組裝已通過來源閘門的EPUB3；`validate`從成品反抽全部文字單元、段落、標題、引文、導航及每條註釋／回鏈核對。圖像的原始範圍／hash／資產文字歸屬須明確，避免圖內文字重複。未支援的來源結構應停止並按規格評估擴充，不以猜測補出結果。

## 驗證與交付

`epubcheck`核對目前產物；`release`另要求本書／規格／產物hash綁定的Apple Books實測，以及全書範圍的完整成品純文字校讀。reader_checks由模板按實際版式盤點，沒有盤點的類型不能隨意標不適用。qa/apple_books_validation.json記錄系統／閱讀器版本、觀察者、時間、reader_checklist_sha256、逐項實際結果及非空白截圖hash；未做不會繼承其他書結果。

下一批／全書須有qa/test_acceptance.json，明列accepted、user_instruction、本書／規格hash及精確測試EPUB路徑／hash。切換批次時先保留該批觀察、配置、產物與有效QA；不同批次使用各自獨立工作區／封存，不能覆寫qa/observations。合併／新閱讀器類型須依TASK_SPEC第四十節另外驗證；未完成本書實測前不宣稱自動全書能力已驗收。

合成測試：使用配置了依賴的Python執行`python scripts/test_generic.py`，全部fixtures在TemporaryDirectory內，結果只證明程式檢查能力，不是任何新書兩輪校對或Books PASS。通用合成測試的結果與實際書籍的校對證據分開保存。

Vision已以純合成圖在允許執行環境確認可啟動；受限沙盒可能阻止引擎初始化，此時程式會清楚報錯而不生成校對結果。按執行環境處理必要的工具許可，不得以失敗輸出或語言模型猜字繞過來源核對。


## 補充QA與當前環境

`python scripts/export_qa.py`由既有封存觀察與成品匯出逐頁QA，不能產生來源觀察；原始行框的像素殘餘存ink_residual_scan.tsv，與人工裁決後的ink_coverage.tsv分開。匯出器不覆寫獨立ink_review.json。`zsh scripts/run.sh qa-check`核對補充來源依賴、風險裁決及全部墨跡mask；release現在還要求這個閘門通過。

新增依賴numpy見requirements.txt。通用測試需要pdftoppm在PATH。新增墨跡拒絕樣例：`python scripts/test_qa.py`。本書視覺決策位於qa/ink_review.json、risk_review.json、term_review.json；不要重跑一次性登錄器偽造新的觀察時間。



## 側欄目錄防回歸

使用navigation_policy.template.json建立待核定策略，新書的題名、層級及註釋歸屬仍須依本書來源填寫。source_heading_hierarchy.json由正式來源標題角色與來源順序形成，不從builder的nav反推。navigation_policy.py在build及成品validate兩端核對來源標題清冊、實際最大深度、全量父項、兄弟順序及章末註釋歸屬；沒有已核定策略時正式候選會被拒絕。

`python scripts/test_navigation_policy.py`含三層正常樹及第四層、後續同級節升根項、第二篇錯掛、重複根項、第二篇註釋遺失等負例。這些是合成程式測試，不能冒稱Books實機PASS。本書每次修導航另保留完整修前／修後outline及ZIP成員比較，正文XHTML／CSS／圖片未變才能沿用相應來源與呈現證據。


## 可選EPUB3 NCX相容性實驗

`config/book.json`的`navigation_compatibility_ncx: true`只在當書導航排查時明確開啟；新書不預設。此設定仍建置EPUB3，保留原NAV，額外產生同一棵樹的NCX及manifest/spine關聯。成品validator先將NAV與獨立來源策略核對，再檢查NCX全部層級／標籤／落點／順序及identifier與NAV/package一致。`test_navigation_ncx.py`提供五項合成正常／拒絕案例。加入NCX不代表目前Books會採用它或實機問題已修好。


## 原印詩節與書前省略

來源明確存在詩歌引文時，以source_role_subtype=verse、verse_indent及布林stanza_start保存真實詩行／詩節；builder只對有來源裁決的詩節加相對留白，不把每個印刷行當詩行。指定省略半扉頁以presentation.omitted_sections逐項保存使用者指令、完整來源頁／單元清單，不改寫來源GT；驗證器對輸出spine與文字分別核對。
