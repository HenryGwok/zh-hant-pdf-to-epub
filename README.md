# 繁體橫排 PDF 轉 EPUB 3

將繁體中文橫排影印書重建為適合 Apple Books 閱讀的流式 EPUB 3。流程包括掃描頁盤點、繁體中文與英文 OCR、跨頁段落重建、書內與側欄目錄，以及註釋的雙向連結。OCR 產生草稿，正式 EPUB 使用完成兩輪原頁核對的文字。

## 環境

- Python 3.12 及 [requirements.txt](requirements.txt) 所列套件
- Poppler 的 `pdftoppm`，用於產生原頁影像
- macOS 與 Swift，供 Apple Vision OCR 及 WebKit 預覽使用
- Java 與 EPUBCheck，供 EPUB 格式檢查使用

## 從一本新書開始

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
zsh scripts/run.sh status
```

將一份完整 PDF 放進 `source/`，再執行以下兩個指令。

```sh
zsh scripts/run.sh inspect --render
zsh scripts/run.sh init
```

`inspect --render` 盤點各頁尺寸與旋轉並渲染頁面。`init` 綁定該 PDF 的 SHA-256，建立待核定的書籍設定。按 [處理流程與設定](scripts/README.md) 核對頁序、裁切和章界，設定代表性測試範圍，並完成兩輪逐頁校對與差異裁決。做 EPUBCheck 前，複製 `config/tools.template.json` 為 `config/tools.json`，填寫工作區內 Java 執行檔與 EPUBCheck JAR 的相對路徑。

先驗證代表性 EPUB 的文字、目錄、註釋和 Apple Books 實際呈現，再處理全書。品質門檻見 [TASK_SPEC.md](TASK_SPEC.md)。原書、掃描影像、轉錄文字、校對資料及 EPUB 成品保存在各自的本機工作區。

## 合成回歸測試

安裝依賴並確認 `pdftoppm` 在 `PATH` 後，可執行以下指令驗證程式。

```sh
python -m unittest discover -s scripts -p 'test_*.py'
```
