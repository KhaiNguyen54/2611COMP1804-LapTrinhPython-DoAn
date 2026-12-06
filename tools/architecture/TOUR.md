# Tour nhà mẫu · Melbourne Studio

Công cụ xem dùng WebGL và camera góc nhìn thứ nhất; không phải video hoặc panorama.
Đồ đạc và bố cục thuộc mô hình minh họa, không đại diện cho hồ sơ trong dữ liệu ML.
Bấm **Tham quan nhà 3D** từ bìa Studio hoặc trong **Dự đoán → Mẫu 3D**.
Trình xem nạp mặt bằng và ảnh trước; tệp GLB chỉ tải khi bấm **Vào tham quan 3D**.
Chọn một điểm trên sơ đồ hoặc nút trong cảnh để đi. Kéo/vuốt cảnh để nhìn quanh,
hoặc dùng các nút mũi tên và phím mũi tên. Phần còn lại của trang cuộn bình thường.
Nếu trình duyệt không dùng được WebGL, mặt bằng tương tác vẫn hoạt động.

## Tệp dữ liệu

Mỗi căn dùng một thư mục trong `ml_pipeline/static/tour/`: `courtyard` hoặc
`terrace`. Cần `house.glb`, `tour.json` và nên có `poster.webp`.
Có thể thêm `views/<station-id>.webp` và đặt `image: true` ở từng điểm đã có ảnh.
Nếu mọi điểm đã có ảnh, dùng `hasViews: true` ở cấp cao nhất.

Mặt bằng dùng mét, trục Y hướng lên, mặt phẳng X/Z. Trục -Z là bắc trên sơ đồ.
`bounds` và `room.bounds` lần lượt là `[minX,minZ,maxX,maxZ]`.
Mỗi điểm cần `id`, `label`, `position`, `lookAt`, tùy chọn `description`,
`room` (id vùng), `floor`, `hidden` (điểm đi qua nhưng không hiện tên).
`links` là cặp ID hai chiều; mỗi đoạn giữa hai điểm phải đi qua cửa và tránh đồ đạc
theo đường thẳng. Các đường đi được tìm từ graph này, không cắt chéo xuyên tường.
Nếu cần đổi tầng, nối qua các vị trí có cao độ đúng trên cầu thang. Từng căn hiện
là thiết kế một tầng. Mặt bằng là sơ đồ tương tác đúng tỷ lệ của vùng minh họa,
không phải bản vẽ kỹ thuật. Kích thước hiển thị lấy trực tiếp từ các vùng.

## Dựng lại và chạy thử

```sh
cd tools/architecture
npm ci
npx --no-install esbuild tour.js --bundle --format=esm --minify --legal-comments=inline --outfile=../../ml_pipeline/static/tour/tour.bundle.js
```

Không cần Node để chạy bản đã bundle. Chạy app thật từ `ml_pipeline`:
Three.js và bộ giải nén Meshopt nằm sẵn trong bundle, không dùng CDN. Các giấy phép đi cùng tài nguyên.

```sh
streamlit run app.py
```

Hoặc chạy độc lập, vẫn từ `ml_pipeline`:

```sh
python -m http.server 8766
```

Mở `http://127.0.0.1:8766/static/tour/?house=courtyard` hoặc `?house=terrace`.
Không mở thẳng tệp HTML bằng file://, vì trình duyệt phải đọc tệp JavaScript,
ảnh, JSON và GLB qua HTTP.
