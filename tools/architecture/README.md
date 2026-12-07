# Thư viện kiến trúc 3D Melbourne Studio

Thư viện có chín mẫu kiến trúc. Tại trang giới thiệu, chọn **Vào công cụ định giá → Mẫu 3D**. Chọn mẫu rồi bấm **Xem mô hình 3D** để tải GLB, xoay và thu phóng. Trình xem hiển thị ảnh WebP ban đầu và dùng lại ảnh khi WebGL không khả dụng. Các mẫu kiến trúc dùng để minh họa và độc lập với dữ liệu định giá.

## Nguồn mô hình

| Phạm vi | Tệp nguồn và tài nguyên |
| --- | --- |
| Mẫu 1, Nhà sân trong | Trang giới thiệu và thư viện dùng chung [courtyard.glb](../../ml_pipeline/static/architecture/courtyard.glb) và [courtyard.webp](../../ml_pipeline/static/architecture/courtyard.webp). Cặp tài nguyên này dùng cùng mô hình và ảnh ngoại thất của tour Nhà sân trong. Xem [nguồn Blender và hướng dẫn xuất tệp](sources/tour/courtyard/README.md). |
| Mẫu 2–9 | Chỉnh trực tiếp tám tệp Blender trong [sources/gallery/](sources/gallery/). Mỗi tên tệp tương ứng một cặp GLB và WebP trong [thư mục tài nguyên của ứng dụng](../../ml_pipeline/static/architecture/). |
| Tour nội thất | Nguồn Blender, ảnh và dữ liệu di chuyển có quy trình riêng trong [hướng dẫn tour](TOUR.md). |

[`build_atlas.py`](build_atlas.py) là công cụ dựng bộ Atlas đời đầu. Đầu ra của script nằm trong `models/` và `source/`. Để bảo trì tám mẫu hiện tại, bắt đầu từ các tệp `.blend` trong `sources/gallery/`.

## Cập nhật một mẫu Blender

1. Mở tệp `.blend` tương ứng trong `sources/gallery/`. Kiểm tra vật liệu và texture trước khi xuất.
2. Xuất hình học và vật liệu từ Blender sang **glTF Binary (.glb)**. Bộ mẫu hiện tại được tối ưu bằng `gltfpack` và dùng `KHR_mesh_quantization`. Ví dụ với mẫu Victorian, chạy các lệnh sau trong thư mục tạm có tệp GLB vừa xuất.

   ```sh
   gltfpack -i victorian-raw.glb -o victorian.glb
   gltf-transform validate victorian.glb
   ```

3. Render ảnh ngoại thất từ cùng cảnh Blender và lưu WebP cùng tên với GLB. Cập nhật tệp nguồn Blender và đúng cặp `<mẫu>.glb`, `<mẫu>.webp` trong thư mục tài nguyên. Giữ nguyên cặp `courtyard.*` khi cập nhật mẫu 2–9.
4. Dựng lại ứng dụng theo [hướng dẫn Docker](../../README.md#chạy-bằng-docker). Mở lại mẫu trên web, kiểm tra ảnh ban đầu, góc mở, xoay một vòng, phóng gần và về góc đầu. Quan sát texture, kính và cạnh ở nhiều góc. Xem [ảnh chụp Three.js, dung lượng GLB và thời gian tải của từng mẫu](review/gallery/README.md) để đối chiếu.

## Cập nhật trình xem Three.js

Sửa [viewer.js](viewer.js) rồi chạy từ thư mục `tools/architecture/`.

```sh
npm ci
npx --no-install esbuild viewer.js --bundle --format=esm --minify --legal-comments=inline --outfile=../../ml_pipeline/static/architecture/viewer.bundle.js
```

Khi cập nhật mã trình xem, đưa cả `viewer.js` và `viewer.bundle.js` vào cùng thay đổi. [Component Streamlit](../../ml_pipeline/ui_architecture.py) đọc bundle này khi chạy. Trình xem dùng [MeshoptDecoder](../../ml_pipeline/static/tour/MESHOPTIMIZER-LICENSE.txt) để đọc mẫu Nhà sân trong. Tour dùng bundle riêng theo [hướng dẫn tour](TOUR.md).
