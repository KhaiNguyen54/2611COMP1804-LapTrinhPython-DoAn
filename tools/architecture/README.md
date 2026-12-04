# Thư viện kiến trúc 3D

Mục **Mẫu 3D** của Streamlit có 9 công trình tự dựng để minh họa, tách khỏi loại nhà, đầu vào dự đoán và dữ liệu giá. Ảnh render được tải trước; bấm **Xem mô hình 3D** mới tải GLB. Nếu WebGL không khả dụng, ảnh render vẫn hiển thị. Bản nhà sân trong có nút phát chuyển động 15 thanh lam.

## Tài nguyên

- `ml_pipeline/static/architecture/*.webp`: ảnh render.
- `ml_pipeline/static/architecture/*.glb`: mô hình đã ghép hình học tĩnh theo vật liệu. Không dùng codec mesh riêng.
- `ml_pipeline/static/architecture/viewer.bundle.js`: gói Three.js dùng tại chỗ, không cần CDN hoặc Node để chạy Streamlit.
- `build_atlas.py`: nguồn Blender dựng lại tám mẫu mới. Nhà sân trong là mẫu đã dựng trong một dự án Blender riêng. Tệp .blend có trong gói chuyển máy, không cần để chạy app.

## Cập nhật công cụ xem

Tại thư mục này, dùng `npm ci` rồi chạy lệnh sau để dựng lại JavaScript. Giữ giấy phép Three.js đi kèm.

```sh
npx --no-install esbuild viewer.js --bundle --format=esm --minify --legal-comments=inline --outfile=../../ml_pipeline/static/architecture/viewer.bundle.js
```

Để dựng lại tám mẫu, dùng Blender 4.3+ vào một bản sao thư mục riêng:
```sh
blender -b --python-exit-code 2 -P build_atlas.py
```

Script ghi ảnh/GLB vào `models/` và tệp Blender vào `source/`. Có thể thêm `-- tower walkup` để chỉ dựng các mẫu đó. Dùng `gltf-transform join goc.glb dich.glb`, rồi kiểm tra lại với `gltf-transform validate dich.glb` trước khi thay tài nguyên trong app.

## Bộ ảnh nâng cấp

Mỗi mẫu có nền và hướng nắng riêng. Trong trình xem, mục **Ánh sáng** cho
phép đổi giữa Theo mẫu, Nắng chiều và Chạng vạng mà không đổi đầu vào định giá.
Chi tiết đèn, lan can, mái, hàng rào và sân đã được thêm vào hình học; một số
vân vật liệu tạo bằng node chỉ có trong ảnh Blender, không có trong GLB.

Để cập nhật nhà sân trong từ tệp Blender gốc đã có:
```sh
blender -b 'Melbourne-Nha-san-trong.blend' --python-exit-code 2 -P upgrade_courtyard.py
python prepare_courtyard.py models/courtyard.glb models/courtyard-clip.glb
gltf-transform join models/courtyard-clip.glb courtyard.glb
```

## Melbourne Studio

Cảnh giới thiệu dùng chung biệt thự sân trong bản mới với mục Mẫu 3D. Xem
[ghi chú nguồn và cách dựng lại](STUDIO-COURTYARD.md). Trình xem tính lại khung
ở từng góc xoay; nút phóng to vẫn cho phép cắt khung có chủ đích.
