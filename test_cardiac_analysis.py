from biomni.tool.pathology import analyze_aortic_diameter_and_geometry
import os
import glob

# Thư mục chứa hình ảnh tim mạch (DICOM, JPG, PNG)
image_dir = "d:\\image"

# Thư mục để lưu kết quả
output_dir = "./output"

# Tạo thư mục output nếu chưa tồn tại
os.makedirs(output_dir, exist_ok=True)

# Tìm tất cả các file hình ảnh trong thư mục
image_extensions = ['*.jpg', '*.jpeg', '*.png', '*.dcm', '*.dicom']
image_files = []

for ext in image_extensions:
    image_files.extend(glob.glob(os.path.join(image_dir, ext)))
    # Tìm cả trong các thư mục con (nếu có)
    image_files.extend(glob.glob(os.path.join(image_dir, '**', ext), recursive=True))

if not image_files:
    print(f"Không tìm thấy file hình ảnh nào trong thư mục {image_dir}")
else:
    print(f"Tìm thấy {len(image_files)} file hình ảnh để phân tích")
    
    # Phân tích từng hình ảnh
    for i, image_path in enumerate(image_files):
        print(f"\nĐang phân tích hình ảnh {i+1}/{len(image_files)}: {image_path}")
        try:
            # Tạo thư mục output riêng cho từng hình ảnh
            image_name = os.path.basename(image_path).split('.')[0]
            image_output_dir = os.path.join(output_dir, image_name)
            os.makedirs(image_output_dir, exist_ok=True)
            
            # Phân tích hình ảnh
            result = analyze_aortic_diameter_and_geometry(image_path, image_output_dir)
            print(f"Kết quả phân tích: {result}")
        except Exception as e:
            print(f"Lỗi khi phân tích hình ảnh {image_path}: {str(e)}")