# Arden Terrace · Carlton, Melbourne

Căn nhà phố một tầng **tự thiết kế**, không phải địa chỉ thật và không đại diện một bản ghi định giá. Vỏ nhà rộng khoảng 5,5 m và dài 17,6 m; cao độ, chiều rộng cửa, phòng và đồ đạc dựng theo mét. Mặt tiền gạch hai màu và mái hiên sắt đúc kể câu chuyện nhà phố Victorian; phía sau cải tạo thành bếp–ăn–khách mở ra hiên và vườn riêng. Có một phòng ngủ chính, phòng làm việc có giường khách, phòng tắm có bồn và khu tắm đứng. Không có tầng trên.

- Nguồn tham khảo, không sao chép lưới/ảnh: [Victorian Heritage Database, nhà phố gạch hai màu có cổng sắt và nền hiên lát tessellation](https://vhd-dr.heritagecouncil.vic.gov.au/places/174841/download-report#page=2); [Museums Victoria về loại hình terrace](https://collections.museumsvictoria.com.au/articles/1238); [Jane Cameron Architects, Fitzroy House](https://janecameronarchitects.com/project/fitzroy-house).
- Tệp Blender chia bộ phận thành nhiều collection chỉnh sửa được. Collection Roof and ceilings chứa mái và trần cho chế độ cắt mái. Bản GLB giữ hình học và vật liệu tương thích trình duyệt, nhưng không mang ánh sáng dựng ảnh và một số chi tiết vân bề mặt riêng của Blender.
- Tuyến tour có các điểm đứng và các đoạn nối qua cửa thật. tours.json dùng tọa độ Three.js/GLB Y-up. check_terrace.py dò va chạm dọc tâm các đoạn ở cao độ camera, 0,76 m và 1,25 m. Đây không phải kiểm chứng tiếp cận hoặc quy chuẩn xây dựng.

    blender -b -t 3 --python-exit-code 1 --python build_terrace.py
    gltf-transform join terrace-house-raw.glb terrace-house.glb --keepNamed false
    gltf-transform validate terrace-house.glb
    blender -b terrace-house.blend -t 3 --python-exit-code 1 --python check_terrace.py
    blender -b -t 3 --python-exit-code 1 --python check_terrace.py -- --glb
    blender -b terrace-house.blend -t 3 --python-exit-code 1 --python render_terrace.py -- 01-exterior 02-living 03-kitchen 04-bedroom 06-cutaway

Bản kiểm 15 đoạn nối tại ba cao độ không gặp vật cản trên cả scene Blender và GLB được nhập lại. glTF Validator báo 0 lỗi, 0 cảnh báo. Tệp GLB không cần bộ giải mã ngoài.

Tùy chọn trình chiếu nhẹ: terrace-house-mobile.glb là cùng hình học nén Meshopt, chỉ dùng khi trình xem có MeshoptDecoder. Dùng terrace-house.glb nếu trình xem không có bộ giải mã. Tệp arden-mat-bang.jpg là ảnh cắt mái Blender có ghi chú khu vực.

    gltf-transform meshopt terrace-house.glb terrace-house-mobile.glb --quantize-position 16 --quantize-normal 10 --quantize-texcoord 16 --quantization-volume scene
    gltf-transform validate terrace-house-mobile.glb
