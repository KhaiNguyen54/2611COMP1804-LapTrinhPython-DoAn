# Melbourne Studio · Biệt thự sân trong

Mô hình Blender tự dựng, phát triển từ tệp chỉnh sửa `source/courtyard.blend` trong
bộ **Melbourne Architecture Atlas v2** đã giao. Không tải, sửa hay đưa mesh/texture
Free3D.io vào dự án. Danh mục chỉ là tham chiếu về mức chi tiết:
[Buildings and Houses](https://free3d.io/category/Buildings-and-Houses/1055).
[Free3D.io mô tả giấy phép](https://free3d.io/about.html) cho phép dùng trong phối
cảnh, nhưng không cho phân phối lại tệp. Kiến trúc này là minh họa, không biểu
diễn một bất động sản trong dữ liệu của mô hình định giá.

Bản mới có mái clerestory lấy sáng, ô mái kính chia khung, tường ốp đá so le,
rèm gấp, máng xối và dây thoát nước, bậc đá bazan, ghế ngoài sân, vườn thoát
nước và dải cây dựng từ hình học. Bản Blender giữ đầy đủ bề mặt/độ nhám
và ánh sáng; GLB giữ hình học và vật liệu tương thích trình duyệt. GLB
vẫn có chuyển động 15 thanh lam gỗ. Tệp WebP là ảnh Blender tĩnh.

## Dựng lại

Dùng Blender 4.3+, tệp courtyard v2 đã có và `gltf-transform` (v4):

```sh
blender -b /path/to/source/courtyard.blend --python-exit-code 1 -P upgrade_studio_courtyard.py
python prepare_courtyard.py studio-courtyard-raw.glb studio-courtyard-clip.glb
gltf-transform join studio-courtyard-clip.glb studio-courtyard.glb
gltf-transform validate studio-courtyard.glb
```

Lệnh Blender xuất thêm `studio-courtyard.blend` chỉnh sửa được. Có thể bỏ
`-- --draft` khi không cần thử bố cục nhanh. Các tệp `-raw.glb` và
`-clip.glb` là trung gian; app chỉ cần `studio-courtyard.webp` và
`studio-courtyard.glb`.
