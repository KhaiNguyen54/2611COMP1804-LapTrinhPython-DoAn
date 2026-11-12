#!/bin/sh
# Vẽ lại hai sơ đồ Mermaid (kiến trúc, ER) thành PNG. Cần mmdc (Mermaid CLI): npm install -g @mermaid-js/mermaid-cli
# Nguồn sơ đồ lấy từ docs/02_KienTruc.md và docs/03_CoSoDuLieu.md; sửa ở đó thì sửa cả hai tệp .mmd ở đây.
cd "$(dirname "$0")"
for f in kien-truc er; do
  mmdc -i "$f.mmd" -o "$f.png" -s 2 -b white
done
