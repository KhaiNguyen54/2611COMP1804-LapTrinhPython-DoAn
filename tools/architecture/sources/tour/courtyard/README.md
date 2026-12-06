# M01 · Nhà sân trong

Căn mẫu nguyên bản một tầng, dựng từ hình học có kích thước theo mét. Đây là thiết kế minh họa, không sao chép căn nhà có thật, không phải hồ sơ thi công và không đại diện cho bất động sản nào trong dữ liệu dự đoán.

- Khối nhà rộng khoảng 11,6 m, sâu 12,8 m; sân trong mở trời khoảng 6 × 6,2 m. Không có tầng giả.
- Sân trước → sảnh → hành lang kính → sân trong → phòng khách; từ phòng khách đến bàn ăn/bếp; hành lang nối đến phòng ngủ; lối bếp đến phòng tắm.
- Gạch đất nung xếp mạch bằng từng viên, lam gỗ, khung kính kim loại tối, mái tôn gấp mí, sàn gỗ, đá vôi, tủ và đồ nội thất tự dựng. Nguồn texture gốc đóng gói trong Blender; GLB mang các bề mặt tương thích trình duyệt, không mang rig đèn Cycles.
- 17 vị trí camera (9 điểm dành cho người xem trên tour, 8 điểm trung chuyển), 16 đoạn đường nội suy. JSON dùng x đông, y cao, z nam như GLB. Mô hình web không dùng nội dung clip quay sẵn.

## Tệp
- `courtyard-house.blend`: chỉnh sửa được; nhóm mái/tường/sàn/nội thất/cây/đèn, các camera ảnh.
- `courtyard-house.glb`: mô hình nén Meshopt; Three.js cần `GLTFLoader.setMeshoptDecoder()`.
- `tours.json`: nhãn vùng phòng, hướng camera và liên kết.
- `poster.webp`: ảnh render thực từ Blender, dùng để mở tour ở chế độ nhẹ.

## Dựng lại
Cần Python với NumPy/Pillow, Blender 4.3+ và glTF Transform 4.

```sh
python textures.py
blender -b -t 7 --python-exit-code 1 --python build_house.py
gltf-transform meshopt courtyard-house-raw.glb courtyard-house.glb --quantize-position 16 --quantize-normal 10 --quantize-texcoord 16 --quantization-volume scene
gltf-transform validate courtyard-house.glb
blender -b courtyard-house.blend -t 2 --python-exit-code 1 --python check_walk.py
blender -b courtyard-house.blend -t 7 --python-exit-code 1 --python render_house.py -- exterior
```

Có thể thay `exterior` bằng `courtyard`, `living`, `kitchen`, `bedroom`, `bath` hoặc `plan`. Ảnh tĩnh dùng Cycles; nếu bản Blender thiếu OpenImageDenoise thì script không cần tính năng đó. Kiểm tra đường đi dùng các tia cao 0,23 / 0,85 / 1,46 / 1,66 m tại giữa đường và lệch ±0,11 m. Đây là kiểm tra camera, không phải chứng nhận kích thước thông hành.

## Tham khảo hướng kiến trúc
- [Ha Architecture — Courtyard House](https://h-a.com.au/projects/courtyard-house/): tầm nhìn qua sân, lớp lam điều tiết ánh sáng.
- [Megowan Architectural — Convertible Courtyards House](https://www.m-a.com.au/project/convertiblecourtyardshouse/): kết nối sân với trục lưu thông.
- [YourHome — Banksia Melbourne technical drawings, tr. 13](https://www.yourhome.gov.au/sites/default/files/2021-08/Technical%20Drawings%20Banksia_Melbourne.pdf#page=13): quy mô tham chiếu các phòng, không dùng mặt bằng gốc.
