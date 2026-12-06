# Kiểm tra thư viện Blender

Đo trên Chromium với WebGL phần mềm và máy chủ Streamlit cục bộ. Thời gian tính từ thao tác mở đến trạng thái sẵn sàng của trình xem. Mỗi mẫu được chọn trong thư viện, kéo xoay bốn lượt khoảng 90°, phóng gần năm nấc và trở về góc đầu.

| Mẫu | Blender | GLB | Render | Trình xem | Byte | Giây |
|---|---|---|---|---|---:|---:|
| 2. Nhà phố Victorian | [.blend](../../sources/gallery/victorian.blend) | [.glb](../../../../ml_pipeline/static/architecture/victorian.glb) | [.webp](../../../../ml_pipeline/static/architecture/victorian.webp) | [PNG](victorian.png) | 823636 | 1.21 |
| 3. Nhà gỗ có hiên | [.blend](../../sources/gallery/weatherboard.blend) | [.glb](../../../../ml_pipeline/static/architecture/weatherboard.glb) | [.webp](../../../../ml_pipeline/static/architecture/weatherboard.webp) | [PNG](weatherboard.png) | 531412 | 0.58 |
| 4. Bungalow mái cánh bướm | [.blend](../../sources/gallery/midcentury.blend) | [.glb](../../../../ml_pipeline/static/architecture/midcentury.glb) | [.webp](../../../../ml_pipeline/static/architecture/midcentury.webp) | [PNG](midcentury.png) | 464980 | 0.69 |
| 5. Nhà song lập đương đại | [.blend](../../sources/gallery/duplex.blend) | [.glb](../../../../ml_pipeline/static/architecture/duplex.glb) | [.webp](../../../../ml_pipeline/static/architecture/duplex.webp) | [PNG](duplex.png) | 667620 | 0.70 |
| 6. Chung cư thấp tầng | [.blend](../../sources/gallery/walkup.blend) | [.glb](../../../../ml_pipeline/static/architecture/walkup.glb) | [.webp](../../../../ml_pipeline/static/architecture/walkup.webp) | [PNG](walkup.png) | 985284 | 0.66 |
| 7. Xưởng gạch cải tạo | [.blend](../../sources/gallery/loft.blend) | [.glb](../../../../ml_pipeline/static/architecture/loft.glb) | [.webp](../../../../ml_pipeline/static/architecture/loft.webp) | [PNG](loft.png) | 548708 | 0.26 |
| 8. Tháp căn hộ | [.blend](../../sources/gallery/tower.blend) | [.glb](../../../../ml_pipeline/static/architecture/tower.glb) | [.webp](../../../../ml_pipeline/static/architecture/tower.webp) | [PNG](tower.png) | 1404104 | 0.80 |
| 9. Tòa nhà hỗn hợp | [.blend](../../sources/gallery/mixed-use.blend) | [.glb](../../../../ml_pipeline/static/architecture/mixed-use.glb) | [.webp](../../../../ml_pipeline/static/architecture/mixed-use.webp) | [PNG](mixed-use.png) | 947804 | 0.66 |

## Đối chiếu Nhà sân trong

- `courtyard.glb` trùng bản gốc, SHA-256 `58e33e8c25b3b7288a20461785bcb283cd2ae4261dd5c85cafee78a140835cb5`.
- `courtyard.webp` trùng bản gốc, SHA-256 `a393ed2ebf8d78f1c64c5b16def89301db87bd31ced6e0f356462acfad902a57`.
